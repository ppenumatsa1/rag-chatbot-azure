# RAG File Service Schema
# This module will contain schemas for file service operations

from pydantic import BaseModel
from typing import List, Optional


class FileUploadResponse(BaseModel):
    """Response for batch upload operations (legacy support)"""
    status: str  # 'success', 'partial_success', or 'failure'
    file_ids: List[str]  # list of blob names for successful uploads
    errors: Optional[List[str]] = None  # per-file error messages if any


class SingleFileUploadResponse(BaseModel):
    """Response for single file upload operations"""
    status: str  # 'success' or 'failure'
    file_id: Optional[str] = None  # blob name for successful upload
    original_filename: str
    size_bytes: int
    upload_duration_ms: float
    message: Optional[str] = None  # success or error message
