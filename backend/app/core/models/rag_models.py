"""
RAG Models Module
Data models for the RAG chatbot system using Pydantic for validation.
Represents conversations, messages, and chat interactions.
"""

from datetime import datetime
from typing import List, Optional, Dict, Any
from uuid import uuid4
from pydantic import BaseModel, Field
from enum import Enum


class MessageRole(str, Enum):
    """Enumeration for message roles in conversation"""

    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class ConversationStatus(str, Enum):
    """Enumeration for conversation status"""

    ACTIVE = "active"
    ARCHIVED = "archived"
    DELETED = "deleted"


class ChatMessage(BaseModel):
    """
    Represents a single message in a conversation.
    Includes metadata for tracking and auditing.
    """

    id: str = Field(
        default_factory=lambda: str(uuid4()), description="Unique message identifier"
    )
    role: MessageRole = Field(..., description="Role of the message sender")
    content: str = Field(
        ..., min_length=1, max_length=8000, description="Message content"
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.utcnow(),
        description="Message timestamp",
    )
    ai_model: Optional[str] = Field(
        None, description="AI model used for assistant messages"
    )
    token_count: Optional[int] = Field(None, description="Token count for the message")
    file_ids: Optional[List[str]] = Field(
        default=None, description="List of file IDs used for context in this message"
    )
    citations: Optional[List[Dict[str, Any]]] = Field(
        default=None, description="Source citations for AI responses"
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict, description="Additional message metadata"
    )

    class Config:
        allow_population_by_field_name = True
        arbitrary_types_allowed = True
        json_encoders = {
            datetime: lambda v: (
                v.isoformat() + "Z" if v.tzinfo is None else v.isoformat()
            )
        }


class Conversation(BaseModel):
    """
    Represents a complete conversation with multiple messages.
    Includes user context and conversation metadata.
    """

    id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="Unique conversation identifier",
    )
    user_id: str = Field(..., description="User identifier from authentication")
    title: Optional[str] = Field(None, max_length=200, description="Conversation title")
    messages: List[ChatMessage] = Field(
        default_factory=list, description="List of messages in conversation"
    )
    status: ConversationStatus = Field(
        default=ConversationStatus.ACTIVE, description="Conversation status"
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.utcnow(),
        description="Creation timestamp",
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.utcnow(),
        description="Last update timestamp",
    )
    total_tokens: int = Field(
        default=0, description="Total tokens used in conversation"
    )
    associated_files: List[str] = Field(
        default_factory=list,
        description="All file IDs associated with this conversation",
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict, description="Additional conversation metadata"
    )

    def add_message(self, message: ChatMessage) -> None:
        """Add a message to the conversation and update metadata"""
        self.messages.append(message)
        self.updated_at = datetime.utcnow()
        if message.token_count:
            self.total_tokens += message.token_count

    def get_recent_messages(self, limit: int = 10) -> List[ChatMessage]:
        """Get the most recent messages for context"""
        return self.messages[-limit:] if len(self.messages) > limit else self.messages

    def generate_title(self) -> str:
        """Generate a title based on the first user message"""
        for message in self.messages:
            if message.role == MessageRole.USER:
                # Take first 50 characters as title
                title = (
                    message.content[:47] + "..."
                    if len(message.content) > 50
                    else message.content
                )
                return title.replace("\n", " ").strip()
        return f"Conversation {self.created_at.strftime('%Y-%m-%d %H:%M')}"

    def add_file_association(self, file_id: str) -> None:
        """Add a file association to the conversation"""
        if file_id not in self.associated_files:
            self.associated_files.append(file_id)
            self.updated_at = datetime.utcnow()

    def get_conversation_files(self) -> List[str]:
        """Get all files associated with this conversation"""
        return self.associated_files

    def has_files(self) -> bool:
        """Check if conversation has associated files"""
        return len(self.associated_files) > 0

    class Config:
        allow_population_by_field_name = True
        arbitrary_types_allowed = True
        json_encoders = {
            datetime: lambda v: (
                v.isoformat() + "Z" if v.tzinfo is None else v.isoformat()
            )
        }


class ConversationSummary(BaseModel):
    """
    Lightweight conversation summary for listing purposes.
    """

    id: str
    user_id: str
    title: str
    message_count: int
    last_message_at: datetime
    status: ConversationStatus
    total_tokens: int = Field(
        default=0, description="Total tokens used in conversation"
    )
    has_files: bool = False
    file_count: int = 0

    class Config:
        allow_population_by_field_name = True
        arbitrary_types_allowed = True
        json_encoders = {
            datetime: lambda v: (
                v.isoformat() + "Z" if v.tzinfo is None else v.isoformat()
            )
        }


class FileMetadata(BaseModel):
    """
    Represents metadata for a file associated with a conversation.
    Used to display file information in the UI.
    """

    file_id: str = Field(..., description="Unique file identifier")
    original_filename: str = Field(..., description="Original filename")
    size_bytes: int = Field(..., description="File size in bytes")
    content_type: str = Field(..., description="MIME type of the file")
    upload_timestamp: datetime = Field(..., description="When the file was uploaded")
    blob_name: str = Field(..., description="Blob storage name/path")

    def format_file_size(self) -> str:
        """Format file size in human-readable format"""
        if self.size_bytes == 0:
            return "0 Bytes"
        k = 1024
        sizes = ["Bytes", "KB", "MB", "GB"]
        i = 0
        size = self.size_bytes
        while size >= k and i < len(sizes) - 1:
            size = size / k
            i += 1
        return f"{size:.1f} {sizes[i]}"

    class Config:
        allow_population_by_field_name = True
        arbitrary_types_allowed = True
        json_encoders = {
            datetime: lambda v: (
                v.isoformat() + "Z" if v.tzinfo is None else v.isoformat()
            )
        }
