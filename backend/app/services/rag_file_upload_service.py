# RAG File Upload Service
# This module will contain file upload and processing logic

import os
import datetime
from datetime import date
from typing import Optional, Dict, List
from dataclasses import dataclass
from fastapi import HTTPException, status, UploadFile
from azure.storage.blob.aio import BlobServiceClient
from azure.identity.aio import DefaultAzureCredential
from azure.core.exceptions import ResourceExistsError
from ..core.config.rag_config import config
from ..core.logs.rag_logs import get_logger

logger = get_logger(__name__)


@dataclass
class FileResult:
    """Result for individual file upload"""

    blob_name: str
    original_filename: str
    size_bytes: int
    upload_duration_ms: float


class FileUploadService:
    def __init__(self, credential=None):
        """Initialize file upload service with Azure clients"""
        # Use shared credential for optimal connection pooling
        from ..core.azure_credentials import get_shared_azure_credential

        self.credential = credential or get_shared_azure_credential()

        self.account_url = config.azure_storage_account_url
        self.container_name = config.azure_storage_container_name

        # Initialize BlobServiceClient with shared credential
        self.blob_service_client = BlobServiceClient(
            account_url=self.account_url,
            credential=self.credential,
        )
        self.container_client = self.blob_service_client.get_container_client(
            self.container_name
        )

    async def validate_file(self, file: UploadFile) -> None:
        """
        Validate individual file for upload.

        Args:
            file (UploadFile): The file to validate

        Raises:
            HTTPException: If file validation fails
        """
        if not file or not file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File is required and must have a filename",
            )

        # Validate MIME type
        allowed_types = {"application/pdf", "text/plain"}
        if file.content_type not in allowed_types:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid file type: {file.content_type}. Allowed types: {', '.join(allowed_types)}",
            )

        # Validate file size (if available)
        if hasattr(file, "size") and file.size:
            max_size = 10 * 1024 * 1024  # 10MB limit per file
            if file.size > max_size:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"File too large: {file.size} bytes. Maximum allowed: {max_size} bytes",
                )

    async def get_file_metadata(self, file_id: str) -> Optional[Dict]:
        """
        Retrieve file metadata from blob storage properties.
        File ID is the blob name.
        """
        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name, blob=file_id
            )
            properties = await blob_client.get_blob_properties()

            # Extract metadata from blob properties
            return {
                "file_id": file_id,
                "original_filename": properties.metadata.get(
                    "original_filename", file_id.split("/")[-1]
                ),
                "size_bytes": properties.size,
                "content_type": properties.content_settings.content_type
                or "application/octet-stream",
                "upload_timestamp": properties.creation_time,
                "blob_name": file_id,
            }
        except Exception as e:
            logger.error(
                f"Failed to get file metadata for {file_id}: {str(e)}", source=__name__
            )
            return None

    async def get_multiple_file_metadata(self, file_ids: List[str]) -> List[Dict]:
        """
        Get metadata for multiple files by their IDs (blob names)

        Args:
            file_ids (List[str]): List of file IDs (blob names)

        Returns:
            List[Dict]: List of file metadata dictionaries
        """
        results = []
        for file_id in file_ids:
            try:
                metadata = await self.get_file_metadata(file_id)
                if metadata:
                    results.append(metadata)
            except Exception as e:
                logger.error(
                    "failed_to_get_file_metadata",
                    file_id=file_id,
                    error=str(e),
                    source=__name__,
                )
                # Continue with other files even if one fails
                continue

        return results

    async def upload_single_file(
        self, user_id: str, file: UploadFile
    ) -> Optional[FileResult]:
        """
        Upload a single file to Azure Blob Storage with proper error handling.
        This method is designed for sequential uploads where we process files one by one.

        Args:
            user_id (str): The user identifier for folder organization
            file (UploadFile): The file to upload

        Returns:
            Optional[FileResult]: File result if successful, None if failed
        """
        file_start_time = datetime.datetime.utcnow()
        container_client = self.container_client

        try:
            # Validate file first
            await self.validate_file(file)

            # Ensure container exists
            try:
                await container_client.create_container()
            except ResourceExistsError:
                pass  # Container already exists            # Generate permanent user folder
            user_folder = f"user_{user_id}"

            # Generate unique blob name with timestamp to avoid conflicts
            sanitized_filename = os.path.basename(file.filename)
            name, ext = os.path.splitext(sanitized_filename)
            timestamp = datetime.datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            blob_name = f"{user_folder}/{name}_{timestamp}{ext}"

            # Prepare metadata
            metadata = {
                "uploader_id": user_id,
                "original_filename": file.filename,
                "upload_timestamp": datetime.datetime.utcnow().isoformat(),
                "user_folder": user_folder,
            }

            # Read file content for size calculation
            content = await file.read()
            file_size = len(content)
            await file.seek(0)  # Reset file pointer

            # Upload to blob storage
            blob_client = container_client.get_blob_client(blob_name)
            await blob_client.upload_blob(
                file.file,
                overwrite=False,
                metadata=metadata,
                max_concurrency=getattr(config, "azure_storage_max_concurrency", 4),
            )  # Calculate metrics
            file_end_time = datetime.datetime.utcnow()
            duration_ms = (file_end_time - file_start_time).total_seconds() * 1000

            logger.debug(
                "single_file_upload_success",
                user_id=user_id,
                filename=file.filename,
                blob_name=blob_name,
                file_size=file_size,
                duration_ms=duration_ms,
                source=__name__,
            )

            return FileResult(
                blob_name=blob_name,
                original_filename=file.filename,
                size_bytes=file_size,
                upload_duration_ms=duration_ms,
            )

        except HTTPException:
            # Re-raise validation errors as-is
            raise
        except ResourceExistsError:
            logger.error(
                "single_file_upload_duplicate",
                user_id=user_id,
                filename=file.filename,
                source=__name__,
            )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"File with name {file.filename} already exists",
            )
        except Exception as e:
            logger.error(
                "single_file_upload_failed",
                user_id=user_id,
                filename=file.filename,
                error=str(e),
                source=__name__,
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to upload file {file.filename}: {str(e)}",
            )
        finally:
            # Ensure file handle is properly closed
            if hasattr(file, "close"):
                try:
                    await file.close()
                except:
                    pass  # Ignore close errors

    async def close(self):
        """Close async clients to avoid unclosed session warnings."""
        try:
            if hasattr(self.blob_service_client, "close"):
                await self.blob_service_client.close()
            # Note: Don't close shared credential here - it's managed centrally
            # The shared credential will be closed during app shutdown
        except Exception as e:
            logger.error(
                "file_upload_service_close_failed", error=str(e), source=__name__
            )
