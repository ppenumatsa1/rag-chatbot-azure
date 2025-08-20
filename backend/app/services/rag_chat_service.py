"""
RAG Chat Service
Handles chat operations, Azure OpenAI integration, and conversation management.
"""

from .chat.azure_client import client as chat_client
from .chat.response_generator import stream_chat_completion
from .chat.azure_client import credential as openai_credential
import json
import re
from typing import AsyncGenerator, Dict, Any, List, Optional
from uuid import uuid4
from datetime import datetime
from ..core.config.rag_config import config
from ..core.logs.rag_logs import get_logger
from ..core.logs.flow_logger import log_conversation_event, log_message_exchange
from ..core.models.rag_models import (
    Conversation,
    ChatMessage,
    MessageRole,
    ConversationStatus,
    ConversationSummary,
    FileMetadata,  # Add FileMetadata import
)

logger = get_logger(__name__)


class ChatService:
    """
    Service for managing chat operations and Azure OpenAI integration.
    Handles conversation flow, message processing, and response generation.
    """

    def __init__(self, search_service=None, cosmos_db=None, file_service=None):
        logger.info("initializing_chat_service")
        # Use shared Azure OpenAI client from azure_client
        self.client = chat_client
        # Store service dependencies (will be injected)
        self._search_service = search_service
        self._cosmos_db = cosmos_db
        self._file_service = file_service

    def get_search_service(self):
        """Get search service instance from main.py"""
        if self._search_service is None:
            from ..main import search_service_instance

            if search_service_instance is None:
                raise RuntimeError("Search service not initialized")
            self._search_service = search_service_instance
        return self._search_service

    def get_cosmos_db(self):
        """Get cosmos db instance from main.py"""
        if self._cosmos_db is None:
            from ..main import cosmos_db_instance

            if cosmos_db_instance is None:
                raise RuntimeError("CosmosDB not initialized")
            self._cosmos_db = cosmos_db_instance
        return self._cosmos_db

    def get_file_service(self):
        """Get file service instance from main.py"""
        if self._file_service is None:
            from ..main import file_upload_service

            if file_upload_service is None:
                raise RuntimeError("File upload service not initialized")
            self._file_service = file_upload_service
        return self._file_service

    async def get_conversation(
        self, conversation_id: str, user_id: str
    ) -> Optional[Conversation]:
        """Retrieve a conversation by ID"""
        logger.debug(
            "fetching_conversation", conversation_id=conversation_id, user_id=user_id
        )
        conv = await self.get_cosmos_db().get_conversation(conversation_id, user_id)
        # Treat deleted conversations as not found
        if conv is None or conv.status == ConversationStatus.DELETED:
            logger.info(
                "Conversation not found or deleted", conversation_id=conversation_id
            )
            return None
        return conv

    async def get_conversation_with_files(
        self, conversation_id: str, user_id: str
    ) -> Optional[Dict]:
        """
        Retrieve a conversation by ID with file metadata included.
        Returns a dictionary with conversation data and file metadata.
        """
        logger.debug(
            "fetching_conversation_with_files",
            conversation_id=conversation_id,
            user_id=user_id,
        )
        conv = await self.get_cosmos_db().get_conversation(conversation_id, user_id)
        # Treat deleted conversations as not found
        if conv is None or conv.status == ConversationStatus.DELETED:
            logger.info(
                "Conversation not found or deleted", conversation_id=conversation_id
            )
            return None

        # Get file metadata for associated files
        file_metadata = []
        if conv.associated_files:
            file_data = await self.get_file_service().get_multiple_file_metadata(
                conv.associated_files
            )
            file_metadata = [FileMetadata(**data) for data in file_data if data]

        # Return conversation data with file metadata
        conv_dict = conv.model_dump()
        conv_dict["file_metadata"] = [meta.model_dump() for meta in file_metadata]

        return conv_dict

    async def list_conversations(
        self, user_id: str, status: Optional[ConversationStatus] = None, limit: int = 20
    ) -> List[ConversationSummary]:
        """List conversations for a user"""
        # Default to active conversations only
        if status is None:
            status = ConversationStatus.ACTIVE
        logger.info(
            "listing_conversations", user_id=user_id, status=status, limit=limit
        )
        return await self.get_cosmos_db().list_conversations(user_id, status, limit)

    async def delete_conversation(self, conversation_id: str, user_id: str) -> None:
        """Delete (archive) a conversation"""
        logger.info(
            "deleting_conversation", conversation_id=conversation_id, user_id=user_id
        )  # Verify conversation exists
        conv = await self.get_cosmos_db().get_conversation(conversation_id, user_id)
        if not conv:
            logger.warning("delete_failed_not_found", conversation_id=conversation_id)
            raise ValueError(
                f"Conversation {conversation_id} not found"
            )  # Perform deletion
        await self.get_cosmos_db().delete_conversation(conversation_id, user_id)

    async def stream_response(
        self,
        user_id: str,
        message_content: str,
        conversation_id: Optional[str] = None,
        model_preference: Optional[str] = None,
        file_ids: Optional[List[str]] = None,  # Add file_ids param
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Stream response for both new conversations and existing ones.
        This is the DRY implementation that handles both scenarios.
        """  # Log conversation stream start at DEBUG level (detailed flow tracking)
        log_conversation_event(
            "stream_start",
            user_id,
            conversation_id,
            "debug",
            has_files=bool(file_ids),
            is_new_conversation=not conversation_id,
        )

        try:
            # Step 1: Handle conversation setup
            if conversation_id:  # Existing conversation - get it
                conversation = await self.get_cosmos_db().get_conversation(
                    conversation_id, user_id
                )
                if not conversation:
                    yield {
                        "type": "error",
                        "data": {"message": "Conversation not found"},
                    }
                    return

                # Add user message to existing conversation
                user_message = ChatMessage(
                    role=MessageRole.USER,
                    content=message_content,
                    timestamp=datetime.utcnow(),
                    file_ids=file_ids or [],  # Add file_ids to user message
                )
                conversation.messages.append(
                    user_message
                )  # Update conversation file associations if files are provided
                if file_ids:
                    for file_id in file_ids:
                        conversation.add_file_association(file_id)

                await self.get_cosmos_db().update_conversation(conversation)
            else:
                # New conversation - create it
                user_message = ChatMessage(
                    role=MessageRole.USER,
                    content=message_content,
                    timestamp=datetime.utcnow(),
                    file_ids=file_ids or [],  # Add file_ids to user message
                )

                conversation = Conversation(
                    user_id=user_id,
                    title="",  # Will be generated after creation
                    messages=[user_message],
                    status=ConversationStatus.ACTIVE,
                    model_preference=model_preference
                    or config.azure_openai_deployment_name_gpt4o_mini,
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow(),
                    associated_files=file_ids
                    or [],  # Add file associations to new conversation
                )  # Save the new conversation
                conversation = await self.get_cosmos_db().create_conversation(
                    conversation
                )

                # Generate proper title using the model's method
                conversation.title = conversation.generate_title()

                # Update the conversation with the generated title
                await self.get_cosmos_db().update_conversation(conversation)

            # Emit user message event
            yield {
                "type": "user_message",
                "data": self._serialize_message(user_message),
            }

            # Emit conversation update event for new conversations (includes title)
            if not conversation_id:
                # Emit initial conversation metadata including token count
                yield {
                    "type": "conversation_update",
                    "data": {
                        "conversation_id": conversation.id,
                        "title": conversation.title,
                        "updated_at": conversation.updated_at.isoformat(),
                        "total_tokens": conversation.total_tokens,
                    },
                }

            # Step 2: Create assistant message placeholder
            assistant_message = ChatMessage(
                role=MessageRole.ASSISTANT,
                content="...",  # Placeholder to satisfy min_length validation
                timestamp=datetime.utcnow(),
            )
            conversation.messages.append(assistant_message)

            # Emit assistant start event
            yield {
                "type": "assistant_start",
                "data": self._serialize_message(assistant_message),
            }

            # Step 3: Delegate streaming logic to response_generator
            messages_payload = [
                {"role": msg.role.value, "content": msg.content}
                for msg in conversation.messages[:-1]
            ]  # RAG: If file_ids provided, retrieve context and collect citations
            citations = []
            if file_ids:
                await self.get_search_service().ensure_search_index(user_id)
                emb = await self.get_search_service().openai_client.embeddings.create(
                    model=config.azure_openai_embedding_deployment,
                    input=message_content,
                )
                qvec = emb.data[0].embedding
                logger.debug(
                    "embedding_vector_info",
                    type=str(type(qvec)),
                    length=len(qvec),
                    sample=qvec[:5],
                )  # Perform vector search for relevant document snippets
                try:
                    # Use the correct vector search format for Azure Search Python SDK
                    from azure.search.documents.models import VectorizedQuery

                    vector_query = VectorizedQuery(
                        vector=qvec, k_nearest_neighbors=5, fields="content_vector"
                    )

                    # Get the search client for the current user's index
                    search_service = self.get_search_service()
                    search_client = search_service.get_search_client(
                        search_service.index_name
                    )

                    results = await search_client.search(
                        search_text="*",
                        vector_queries=[vector_query],
                        top=5,
                    )
                except Exception as e:
                    logger.error("vector_search_error", error=str(e))
                    results = []

                snippets = []
                doc_count = 0
                relevant_docs = []

                # Iterate over search results (async iterable or list)
                if hasattr(results, "__aiter__"):
                    async for doc in results:
                        doc_count += 1
                        logger.debug("vector_search_result_doc", doc=dict(doc))
                        # Only include docs matching file_ids
                        if doc.get("blob_name") in file_ids:
                            relevant_docs.append(doc)
                else:
                    for doc in results:
                        doc_count += 1
                        logger.debug("vector_search_result_doc", doc=dict(doc))
                        if doc.get("blob_name") in file_ids:
                            relevant_docs.append(doc)

                # Sort by score and take top 3 for citations
                relevant_docs.sort(
                    key=lambda x: x.get("@search.score", 0), reverse=True
                )
                top_citations = relevant_docs[:3]

                # Build citations and snippets
                for doc in top_citations:
                    citations.append(
                        {
                            "source_id": doc.get("id", ""),
                            "chunk_text": (
                                doc.get("content", "")[:200] + "..."
                                if len(doc.get("content", "")) > 200
                                else doc.get("content", "")
                            ),
                            "filename": doc.get(
                                "original_filename", doc.get("file_name", "")
                            ),
                            "score": doc.get("@search.score"),
                            "metadata": {
                                "chunk_index": doc.get("chunk_index"),
                                "blob_name": doc.get("blob_name"),
                            },
                        }
                    )
                    snippets.append(doc["content"])

                logger.debug(
                    "vector_search_result_count",
                    count=doc_count,
                    citations_count=len(citations),
                )

                if snippets:
                    system_prompt = (
                        "You are a knowledgeable and concise assistant. "
                        "Leverage the following document excerpts to craft clear, accurate responses. "
                        "Prefer one-line responses when possible, but expand to three lines maximum if needed for clarity. "
                        "Do not include information outside the provided context.\n\n"
                        + "\n---\n".join(snippets)
                    )
                    logger.debug("system_prompt_for_llm", prompt=system_prompt)
                    messages_payload.insert(
                        0, {"role": "system", "content": system_prompt}
                    )

            deployment = (
                model_preference
                or conversation.model_preference
                or config.azure_openai_deployment_name_gpt4o_mini
            )  # Log LLM request metadata at DEBUG level (detailed info)
            logger.debug(
                "llm_request_metadata",
                message_count=len(messages_payload),
                has_system_prompt=len(messages_payload) > 0
                and messages_payload[0].get("role") == "system",
                current_message_length=len(message_content),
                model=deployment,
            )

            async for event in stream_chat_completion(messages_payload, deployment):
                # Update assistant_message on complete event
                if event["type"] == "assistant_complete":
                    # Finalize assistant message content
                    final_content = event["data"]["final_content"]
                    assistant_message.content = final_content
                    assistant_message.ai_model = deployment

                    # Log the LLM response metadata at DEBUG level (detailed info)
                    logger.debug(
                        "llm_response_completed",
                        model=deployment,
                        response_length=len(final_content),
                        token_count=len(final_content.split()),
                        has_citations=len(citations) > 0 if citations else False,
                    )

                    # Add citations if available
                    if citations:
                        assistant_message.citations = citations
                    # Approximate token count by word count
                    token_count = len(final_content.split())
                    assistant_message.token_count = (
                        token_count  # Update conversation total tokens
                    )
                    conversation.total_tokens = sum(
                        m.token_count or 0 for m in conversation.messages
                    )
                    conversation.updated_at = datetime.utcnow()
                    await self.get_cosmos_db().update_conversation(
                        conversation
                    )  # Log completed message exchange at INFO level
                    log_message_exchange(
                        user_id,
                        conversation.id,
                        is_new_conversation=not conversation_id,
                        source=__name__,
                        model=deployment,
                        has_citations=bool(citations),
                        token_count=conversation.total_tokens,
                    )

                    # include conversation and token info in event data
                    event["data"]["conversation_id"] = conversation.id
                    event["data"]["total_tokens"] = conversation.total_tokens
                    # Include citations in the response event
                    if citations:
                        event["data"]["citations"] = citations
                yield event

            # Emit done event
            yield {"type": "done", "data": {"conversation_id": conversation.id}}

        except Exception as e:
            logger.error(
                "stream_response_error",
                error=str(e),
                user_id=user_id,
                conversation_id=conversation_id,
                message_length=len(message_content) if message_content else 0,
            )
            yield {"type": "error", "data": {"message": f"Unexpected error: {str(e)}"}}
        finally:
            # NOTE: Azure OpenAI client and credential cleanup is now handled at application shutdown in main.py
            pass

    def _fix_markdown_formatting(self, content: str) -> str:
        """Fix common markdown formatting issues in AI responses"""
        if not content:
            return content

        # Fix numbered lists (ensure space after number)
        content = re.sub(r"^(\d+\.)([^\s])", r"\1 \2", content, flags=re.MULTILINE)

        # Fix headings (ensure space after #)
        content = re.sub(r"^(#{1,6})([^\s#])", r"\1 \2", content, flags=re.MULTILINE)

        # Fix bold/italic formatting
        content = re.sub(r"\*\*([^*]+)\*\*", r"**\1**", content)
        content = re.sub(r"\*([^*]+)\*", r"*\1*", content)

        return content

    def _serialize_message(self, message: ChatMessage) -> Dict[str, Any]:
        """Serialize a ChatMessage to a JSON-compatible dictionary"""
        data = message.dict()

        # Convert datetime objects to ISO format strings
        if "timestamp" in data and isinstance(data["timestamp"], datetime):
            data["timestamp"] = data["timestamp"].isoformat()
        if "created_at" in data and isinstance(data["created_at"], datetime):
            data["created_at"] = data["created_at"].isoformat()
        if "updated_at" in data and isinstance(data["updated_at"], datetime):
            data["updated_at"] = data["updated_at"].isoformat()

        return data

    async def close(self):
        """Close method for consistency with other services."""
        # ChatService doesn't have any long-lived connections to close
        # OpenAI client is managed separately, other services manage their own connections
        logger.info("Chat service close called - no action needed")


# Module-level service instance for backward compatibility
# Will be initialized with shared services in main.py
chat_service = None
