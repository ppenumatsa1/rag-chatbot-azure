# RAG File Routes
# This module contains API routes for file operations with Microsoft Entra ID authentication

from fastapi import APIRouter, File, UploadFile, HTTPException, status, Depends
from fastapi.responses import StreamingResponse
from typing import List, Annotated
import json
import asyncio
from ..services.rag_file_upload_service import FileUploadService, FileResult
from ..core.schemas.rag_file_service_schema import (
    FileUploadResponse,
    SingleFileUploadResponse,
)
from ..core.schemas.rag_search_service_schema import ProcessFilesRequest
from ..core.auth.dependencies import RequireAuthentication, get_current_user
from ..core.auth.user_context import User
from ..core.logs.flow_logger import (
    log_flow_event,
    log_operation_timing,
    log_sse_milestone,
    log_batch_operation,
    FlowTracker,
)

router = APIRouter(prefix="/files", tags=["files"])


# Get service instances from main.py (initialized with shared credentials)
def get_file_upload_service():
    from ..main import file_upload_service

    if file_upload_service is None:
        raise HTTPException(
            status_code=503, detail="File upload service not initialized"
        )
    return file_upload_service


def get_search_service():
    from ..main import search_service_instance

    if search_service_instance is None:
        raise HTTPException(status_code=503, detail="Search service not initialized")
    return search_service_instance


@router.post(
    "/upload",
    response_model=SingleFileUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_single_file_endpoint(
    current_user: Annotated[User, RequireAuthentication],
    file: UploadFile = File(...),
):
    """
    Upload a single file to Azure Blob Storage (authenticated).
    For multiple files, call this endpoint multiple times.
    """
    user_id = current_user.get_unique_user_id()

    with FlowTracker(
        "file_upload_single",
        user_id,
        filename=file.filename,
        file_size=getattr(file, "size", 0),
    ) as tracker:

        # Upload file
        upload_result: FileResult = await get_file_upload_service().upload_single_file(
            user_id, file
        )

        tracker.update_context(
            blob_name=upload_result.blob_name, size_bytes=upload_result.size_bytes
        )

        # Process file for search indexing if upload was successful
        indexing_result = None
        if upload_result:
            try:
                log_flow_event(
                    "file_indexing_start",
                    user_id,
                    filename=file.filename,
                    blob_name=upload_result.blob_name,
                    source=__name__,
                )

                process_request = ProcessFilesRequest(
                    user_id=user_id,
                    successful_uploads=[
                        {
                            "blob_name": upload_result.blob_name,
                            "original_filename": upload_result.original_filename,
                            "size_bytes": upload_result.size_bytes,
                            "upload_duration_ms": upload_result.upload_duration_ms,
                        }
                    ],
                )

                indexing_result = await get_search_service().process_files_for_user(
                    process_request
                )

                log_operation_timing(
                    "file_indexing",
                    user_id,
                    0,
                    indexing_result and indexing_result.status == "success",
                    chunks_indexed=(
                        indexing_result.successful_chunks if indexing_result else 0
                    ),
                    source=__name__,
                )

            except Exception as e:
                log_operation_timing(
                    "file_indexing", user_id, 0, False, error=str(e), source=__name__
                )
                indexing_result = None

        # Update tracker with final results
        search_enabled = indexing_result and indexing_result.status == "success"
        tracker.update_context(
            search_enabled=search_enabled,
            chunks_created=indexing_result.successful_chunks if indexing_result else 0,
        )

        message = (
            "File uploaded and ready for questions!"
            if search_enabled
            else "File uploaded but search indexing failed"
        )

        return SingleFileUploadResponse(
            status="success",
            file_id=upload_result.blob_name,
            original_filename=upload_result.original_filename,
            size_bytes=upload_result.size_bytes,
            upload_duration_ms=upload_result.upload_duration_ms,
            message=message,
        )


@router.post("/upload/stream")
async def upload_files_stream(
    current_user: Annotated[User, RequireAuthentication],
    files: List[UploadFile] = File(...),
):
    """
    Upload multiple files with streaming progress updates via SSE (authenticated).
    Provides real-time updates for: upload → processing → indexing → complete
    """
    user_id = current_user.get_unique_user_id()

    async def generate_upload_stream():
        successful_uploads = []
        batch_start_time = asyncio.get_event_loop().time()

        try:
            # Log batch upload start at INFO level (essential milestone)
            log_flow_event(
                "file_upload_batch_start",
                user_id,
                source=__name__,
                total_files=len(files),
            )
            yield f"data: {json.dumps({'type': 'upload_started', 'data': {'total_files': len(files)}})}\n\n"

            for file_index, file in enumerate(files):
                file_id = None
                try:
                    # Log individual file events at DEBUG level (detailed progress)
                    log_flow_event(
                        "file_upload_start",
                        user_id,
                        "debug",
                        file_index=file_index,
                        filename=file.filename,
                    )
                    yield f"data: {json.dumps({'type': 'file_stage', 'data': {'file_index': file_index, 'filename': file.filename, 'stage': 'uploading', 'progress': 0}})}\n\n"

                    # Simulate upload progress with reduced logging
                    for progress in [25, 50, 75, 100]:
                        await asyncio.sleep(0.1)  # Small delay for demo
                        if (
                            progress == 100
                        ):  # Only log completion, not intermediate progress
                            yield f"data: {json.dumps({'type': 'file_progress', 'data': {'file_index': file_index, 'filename': file.filename, 'stage': 'uploading', 'progress': progress}})}\n\n"

                    # Actual upload
                    upload_result: FileResult = (
                        await get_file_upload_service().upload_single_file(
                            user_id, file
                        )
                    )

                    if not upload_result:
                        yield f"data: {json.dumps({'type': 'file_error', 'data': {'file_index': file_index, 'filename': file.filename, 'error': 'Upload failed'}})}\n\n"
                        continue

                    file_id = upload_result.blob_name
                    successful_uploads.append(upload_result)

                    # Log processing start at DEBUG level (detailed progress)
                    log_flow_event(
                        "file_processing_start",
                        user_id,
                        "debug",
                        file_index=file_index,
                        filename=file.filename,
                        file_id=file_id,
                    )
                    yield f"data: {json.dumps({'type': 'file_stage', 'data': {'file_index': file_index, 'filename': file.filename, 'file_id': file_id, 'stage': 'processing'}})}\n\n"
                    await asyncio.sleep(0.3)  # Simulate processing time

                    # Log indexing start at DEBUG level (detailed progress)
                    log_flow_event(
                        "file_indexing_start",
                        user_id,
                        "debug",
                        file_index=file_index,
                        filename=file.filename,
                        file_id=file_id,
                    )
                    yield f"data: {json.dumps({'type': 'file_stage', 'data': {'file_index': file_index, 'filename': file.filename, 'file_id': file_id, 'stage': 'indexing'}})}\n\n"

                    # Process file for search indexing
                    process_request = ProcessFilesRequest(
                        user_id=user_id,
                        successful_uploads=[
                            {
                                "blob_name": upload_result.blob_name,
                                "original_filename": upload_result.original_filename,
                                "size_bytes": upload_result.size_bytes,
                                "upload_duration_ms": upload_result.upload_duration_ms,
                            }
                        ],
                    )

                    indexing_result = await get_search_service().process_files_for_user(
                        process_request
                    )

                    # SSE Milestone: Complete
                    search_enabled = (
                        indexing_result and indexing_result.status == "success"
                    )
                    chunks_created = (
                        indexing_result.successful_chunks if indexing_result else 0
                    )
                    # Log file completion at DEBUG level (detailed progress)
                    log_flow_event(
                        "file_complete",
                        user_id,
                        "debug",
                        file_index=file_index,
                        filename=file.filename,
                        file_id=file_id,
                        search_enabled=search_enabled,
                        chunks_created=chunks_created,
                    )

                    yield f"data: {json.dumps({'type': 'file_complete', 'data': {'file_index': file_index, 'filename': file.filename, 'file_id': file_id, 'search_enabled': search_enabled, 'chunks_created': chunks_created}})}\n\n"
                except Exception as e:
                    log_operation_timing(
                        "file_upload",
                        user_id,
                        0,
                        False,
                        filename=file.filename,
                        error=str(e),
                    )
                    yield f"data: {json.dumps({'type': 'file_error', 'data': {'file_index': file_index, 'filename': file.filename, 'error': str(e)}})}\n\n"

            # Log batch completion at INFO level (essential milestone)
            batch_duration_ms = (
                asyncio.get_event_loop().time() - batch_start_time
            ) * 1000
            log_batch_operation(
                "file_upload",
                user_id,
                len(files),
                len(successful_uploads),
                batch_duration_ms,
                source=__name__,
            )

            # Log batch complete event at DEBUG level
            log_flow_event(
                "batch_complete",
                user_id,
                "debug",
                successful_count=len(successful_uploads),
                total_count=len(files),
            )
            yield f"data: {json.dumps({'type': 'upload_complete', 'data': {'message': f'Processed {len(successful_uploads)} of {len(files)} files successfully', 'successful_count': len(successful_uploads), 'total_count': len(files)}})}\n\n"

        except Exception as e:
            log_operation_timing(
                "batch_upload_stream", user_id, 0, False, error=str(e), source=__name__
            )
            yield f"data: {json.dumps({'type': 'error', 'data': {'error': str(e)}})}\n\n"

    return StreamingResponse(
        generate_upload_stream(),
        media_type="text/plain",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Content-Type": "text/plain; charset=utf-8",
        },
    )
