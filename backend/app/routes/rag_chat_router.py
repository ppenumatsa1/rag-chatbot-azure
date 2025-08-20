"""
RAG Chat Routes
FastAPI routes for chat operations with Microsoft Entra ID authentication and validation.
"""

from fastapi import APIRouter, HTTPException, status, Depends
from fastapi.responses import StreamingResponse
from typing import Optional, Annotated
import json
from ..core.logs.flow_logger import (
    log_flow_event,
    log_operation_timing,
    conditional_log_files,
    log_conversation_event,
    FlowTracker,
)
from ..core.logs.rag_logs import get_logger

# Get logger for non-flow specific logging
logger = get_logger(__name__)
from ..core.models.rag_models import ConversationStatus
from ..core.schemas.rag_chat_service_schema import MessageRequest
from ..core.auth.dependencies import RequireAuthentication, get_current_user
from ..core.auth.user_context import User


# Get the chat service instance from main.py (initialized with shared services)
def get_chat_service():
    from ..main import chat_service_instance

    if chat_service_instance is None:
        raise HTTPException(status_code=503, detail="Chat service not initialized")
    return chat_service_instance


router = APIRouter(prefix="/chat", tags=["chat"])


@router.get("/conversations/{conversation_id}", response_model=None)
async def get_conversation(
    conversation_id: str, current_user: Annotated[User, RequireAuthentication]
):
    """Get a specific conversation by ID with file metadata (authenticated)"""
    user_id = current_user.get_unique_user_id()

    with FlowTracker(
        "conversation_retrieve", user_id, conversation_id=conversation_id
    ) as tracker:
        conversation_data = await get_chat_service().get_conversation_with_files(
            conversation_id, user_id
        )

        if not conversation_data:
            tracker.update_context(reason="not_found")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found"
            )

        message_count = len(conversation_data.get("messages", []))
        tracker.update_context(message_count=message_count)

        return {"status": "success", "data": conversation_data}


@router.get("/conversations", response_model=None)
async def list_conversations(
    current_user: Annotated[User, RequireAuthentication],
    status: Optional[ConversationStatus] = None,
    limit: int = 20,
):
    """List conversations for the current authenticated user"""
    user_id = current_user.get_unique_user_id()

    context = {"status_filter": status.value if status else "all", "limit": limit}

    with FlowTracker("conversations_list", user_id, **context) as tracker:
        conversations = await get_chat_service().list_conversations(
            user_id=user_id, status=status, limit=limit
        )

        tracker.update_context(conversation_count=len(conversations))
        return {"status": "success", "data": conversations}


@router.delete("/conversations/{conversation_id}", response_model=None)
async def delete_conversation(
    conversation_id: str, current_user: Annotated[User, RequireAuthentication]
):
    """Delete a conversation and return success status (authenticated)"""
    user_id = current_user.get_unique_user_id()

    with FlowTracker(
        "conversation_delete", user_id, conversation_id=conversation_id
    ) as tracker:
        try:
            await get_chat_service().delete_conversation(conversation_id, user_id)
            return {"status": "success"}

        except ValueError as e:
            tracker.update_context(reason="not_found")
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/user/profile")
async def get_user_profile(current_user: Annotated[User, RequireAuthentication]):
    """Get current authenticated user profile"""
    user_id = current_user.get_unique_user_id()

    # Use debug level for profile access - less critical for flow tracing
    logger.debug(
        "flow_user_profile_accessed",
        user_id=user_id,
        display_name=current_user.display_name,
    )

    return {
        "user_id": current_user.id,
        "unique_user_id": user_id,
        "display_name": current_user.display_name,
        "email": current_user.email,
        "tenant_id": current_user.tenant_id,
        "roles": [role.value for role in current_user.roles],
        "authenticated_at": current_user.authenticated_at.isoformat(),
        "scopes_count": len(current_user.scopes),
    }


@router.post("/conversations/stream", response_model=None)
async def create_conversation_stream(
    message: MessageRequest, current_user: Annotated[User, RequireAuthentication]
):
    """Create a new conversation with streaming response (authenticated)"""
    user_id = current_user.get_unique_user_id()

    # Log new conversation creation at DEBUG level (detailed flow tracking)
    log_flow_event(
        "create_start",
        user_id,
        "debug",
        message_length=len(message.content),
        model=message.model_preference,
        has_files=bool(message.file_ids),
        source=__name__,
    )

    # Conditionally log file details only when files are present
    conditional_log_files(message.file_ids, user_id, "conversation_create")

    try:

        async def generate_stream():
            async for event in get_chat_service().stream_response(
                user_id=user_id,
                message_content=message.content,
                conversation_id=None,  # New conversation
                model_preference=message.model_preference,
                file_ids=message.file_ids,  # Pass file_ids for RAG
            ):
                yield f"data: {json.dumps(event)}\n\n"

        return StreamingResponse(
            generate_stream(),
            media_type="text/plain",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type",
            },
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
        )


@router.post("/conversations/{conversation_id}/messages/stream", response_model=None)
async def add_message_stream(
    conversation_id: str,
    message: MessageRequest,
    current_user: Annotated[User, RequireAuthentication],
):
    """Add a message to existing conversation with streaming response (authenticated)"""
    user_id = current_user.get_unique_user_id()

    # Log multi-turn message addition at DEBUG level (detailed flow tracking)
    log_flow_event(
        "message_add_start",
        user_id,
        "debug",
        conversation_id=conversation_id,
        message_length=len(message.content),
        model=message.model_preference,
        has_files=bool(message.file_ids),
        source=__name__,
    )

    # Conditionally log file details only when files are present
    conditional_log_files(message.file_ids, user_id, "message_add")

    try:

        async def generate_stream():
            async for event in get_chat_service().stream_response(
                user_id=user_id,
                message_content=message.content,
                conversation_id=conversation_id,
                model_preference=message.model_preference,
                file_ids=message.file_ids,  # Pass file_ids for RAG
            ):
                yield f"data: {json.dumps(event)}\n\n"

        return StreamingResponse(
            generate_stream(),
            media_type="text/plain",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type",
            },
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
        )
