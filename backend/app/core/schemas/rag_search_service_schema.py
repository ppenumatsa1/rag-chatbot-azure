# RAG Search Service Schema
# This module will contain schemas for search service operations

from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field


class DocumentChunk(BaseModel):
    """Schema for a document chunk to be indexed"""

    id: str = Field(..., description="Unique identifier for the chunk")
    user_id: str = Field(..., description="User ID who uploaded the document")
    file_name: str = Field(..., description="Original filename")
    file_date: datetime = Field(..., description="Date when file was uploaded")
    updated_date: datetime = Field(..., description="Last update timestamp")
    chunk_index: int = Field(..., description="Index of this chunk within the document")
    content: str = Field(..., description="Text content of the chunk")
    content_vector: List[float] = Field(
        ..., description="Vector embedding of the content"
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict, description="Additional metadata"
    )


class ChunkingRequest(BaseModel):
    """Request schema for chunking files"""

    user_id: str = Field(..., description="User ID")
    blob_names: List[str] = Field(..., description="List of blob names to process")


class ChunkingResult(BaseModel):
    """Result schema for chunking operation"""

    blob_name: str = Field(..., description="Blob name that was processed")
    original_filename: str = Field(..., description="Original filename")
    chunks_created: int = Field(..., description="Number of chunks created")
    total_tokens: int = Field(..., description="Total tokens processed")
    processing_duration_ms: float = Field(
        ..., description="Processing time in milliseconds"
    )


class IndexingResult(BaseModel):
    """Result schema for indexing operation"""

    status: str = Field(..., description="Status of indexing operation")
    total_chunks: int = Field(..., description="Total chunks to be indexed")
    successful_chunks: int = Field(..., description="Successfully indexed chunks")
    failed_chunks: int = Field(..., description="Failed to index chunks")
    index_name: str = Field(..., description="Search index name used")
    processing_duration_ms: float = Field(
        ..., description="Total processing time in milliseconds"
    )
    chunking_results: List[ChunkingResult] = Field(
        ..., description="Per-file chunking results"
    )


class SearchIndexStatus(BaseModel):
    """Schema for search index status"""

    index_name: str = Field(..., description="Name of the search index")
    exists: bool = Field(..., description="Whether the index exists")
    document_count: int = Field(default=0, description="Number of documents in index")
    created_date: Optional[datetime] = Field(None, description="Index creation date")


class ProcessFilesRequest(BaseModel):
    """Request schema for processing files"""

    user_id: str = Field(..., description="User ID")
    successful_uploads: List[Dict[str, Any]] = Field(
        ..., description="List of successfully uploaded files from upload service"
    )

    @classmethod
    def from_upload_result(cls, user_id: str, upload_result) -> "ProcessFilesRequest":
        """Create ProcessFilesRequest from UploadResult"""
        successful_uploads = []
        for file_result in upload_result.successful_uploads:
            successful_uploads.append(
                {
                    "blob_name": file_result.blob_name,
                    "original_filename": file_result.original_filename,
                    "size_bytes": file_result.size_bytes,
                    "upload_duration_ms": file_result.upload_duration_ms,
                }
            )

        return cls(user_id=user_id, successful_uploads=successful_uploads)
