"""
RAG Chat Service Schema
API request/response schemas for chat service operations.
Provides validation and documentation for chat endpoints.
"""

from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, validator
from ..models.rag_models import MessageRole, ConversationStatus, ChatMessage


class Citation(BaseModel):
    """Schema for source citation/chunk information"""

    source_id: str = Field(..., description="Unique identifier for the source chunk")
    chunk_text: str = Field(..., description="Text content of the cited chunk")
    filename: str = Field(..., description="Original filename of the document")
    score: Optional[float] = Field(None, description="Relevance score from search")
    metadata: Optional[Dict[str, Any]] = Field(
        default_factory=dict, description="Additional metadata about the source"
    )


class MessageRequest(BaseModel):
    """Request schema for sending a message"""

    content: str = Field(
        ..., min_length=1, max_length=8000, description="Message content"
    )
    model_preference: Optional[str] = Field(
        default="gpt-4o-mini",
        description="Preferred AI model (gpt-4o or gpt-4o-mini)",
    )
    file_ids: Optional[List[str]] = Field(
        default=None,
        description="List of blob names (file IDs) to retrieve context from",
    )

    @validator("content")
    def validate_message_content(cls, v):
        """Validate message content is not just whitespace"""
        if not v.strip():
            raise ValueError("Message cannot be empty or only whitespace")
        return v.strip()

    @validator("model_preference")
    def validate_model_preference(cls, v):
        """Validate model preference is supported"""
        if v is not None:
            valid_models = ["gpt-4o", "gpt-4o-mini"]
            if v not in valid_models:
                raise ValueError(f"Model must be one of: {', '.join(valid_models)}")
        return v


class ChatRequest(BaseModel):
    """Request schema for sending a chat message"""

    message: str = Field(
        ..., min_length=1, max_length=8000, description="User message content"
    )
    conversation_id: Optional[str] = Field(
        None, description="Existing conversation ID (optional for new conversation)"
    )
    model_preference: Optional[str] = Field(
        default="gpt-4o-mini",
        description="Preferred AI model (gpt-4o or gpt-4o-mini)",
    )
    include_history: bool = Field(
        default=True, description="Whether to include conversation history in context"
    )
    file_ids: Optional[List[str]] = Field(
        default=None,
        description="List of blob names (file IDs) to retrieve context from",
    )

    @validator("message")
    def validate_message_content(cls, v):
        """Validate message content is not just whitespace"""
        if not v.strip():
            raise ValueError("Message cannot be empty or only whitespace")
        return v.strip()

    @validator("model_preference")
    def validate_model_preference(cls, v):
        """Validate model preference is supported"""
        if v is not None:
            valid_models = ["gpt-4o", "gpt-4o-mini"]
            if v not in valid_models:
                raise ValueError(f"Model must be one of: {', '.join(valid_models)}")
        return v


class ChatResponse(BaseModel):
    """Response schema for chat operations"""

    conversation_id: str = Field(..., description="Conversation identifier")
    message_id: str = Field(..., description="Response message identifier")
    content: str = Field(..., description="AI response content")
    model_used: str = Field(..., description="AI model used for response")
    token_count: Optional[int] = Field(
        None, description="Tokens used for this response"
    )
    timestamp: datetime = Field(..., description="Response timestamp")
    is_new_conversation: bool = Field(
        ..., description="Whether this started a new conversation"
    )

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class ConversationCreateRequest(BaseModel):
    """Request schema for creating a new conversation"""

    title: Optional[str] = Field(
        None, max_length=200, description="Optional conversation title"
    )
    initial_message: Optional[str] = Field(
        None, max_length=8000, description="Optional initial message"
    )


class ConversationUpdateRequest(BaseModel):
    """Request schema for updating conversation metadata"""

    title: Optional[str] = Field(
        None, max_length=200, description="New conversation title"
    )
    status: Optional[ConversationStatus] = Field(
        None, description="New conversation status"
    )


class ConversationListRequest(BaseModel):
    """Request schema for listing conversations with pagination"""

    limit: int = Field(
        default=20, ge=1, le=100, description="Number of conversations to return"
    )
    offset: int = Field(default=0, ge=0, description="Number of conversations to skip")
    status: Optional[ConversationStatus] = Field(
        None, description="Filter by conversation status"
    )
    search: Optional[str] = Field(
        None, max_length=100, description="Search term for conversation titles"
    )


class ConversationResponse(BaseModel):
    """Response schema for conversation operations"""

    id: str = Field(..., description="Conversation identifier")
    user_id: str = Field(..., description="User identifier")
    title: str = Field(..., description="Conversation title")
    messages: List[ChatMessage] = Field(..., description="Conversation messages")
    status: ConversationStatus = Field(..., description="Conversation status")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    total_tokens: int = Field(..., description="Total tokens used")
    message_count: int = Field(..., description="Number of messages in conversation")
    associated_files: List[str] = Field(
        default_factory=list,
        description="List of file IDs associated with this conversation",
    )
    has_files: bool = Field(
        default=False, description="Whether this conversation has associated files"
    )
    file_count: int = Field(
        default=0, description="Number of files associated with this conversation"
    )

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class ConversationSummaryResponse(BaseModel):
    """Response schema for conversation summaries"""

    id: str = Field(..., description="Conversation identifier")
    title: str = Field(..., description="Conversation title")
    message_count: int = Field(..., description="Number of messages")
    last_message_at: datetime = Field(..., description="Timestamp of last message")
    status: ConversationStatus = Field(..., description="Conversation status")
    total_tokens: int = Field(..., description="Total tokens used")
    has_files: bool = Field(
        default=False, description="Whether this conversation has associated files"
    )
    file_count: int = Field(
        default=0, description="Number of files associated with this conversation"
    )

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class ConversationListResponse(BaseModel):
    """Response schema for conversation listings"""

    conversations: List[ConversationSummaryResponse] = Field(
        ..., description="List of conversations"
    )
    total_count: int = Field(..., description="Total number of conversations")
    limit: int = Field(..., description="Request limit")
    offset: int = Field(..., description="Request offset")
    has_more: bool = Field(..., description="Whether more conversations are available")


class ErrorResponse(BaseModel):
    """Standard error response schema"""

    error: str = Field(..., description="Error type")
    message: str = Field(..., description="Error message")
    details: Optional[Dict[str, Any]] = Field(
        None, description="Additional error details"
    )
    timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="Error timestamp"
    )

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}
