"""
RAG Database Module
Handles Azure Cosmos DB connections and operations with retry logic and error handling.
"""

import logging
from typing import List, Optional
from azure.cosmos import CosmosClient, ContainerProxy, DatabaseProxy, exceptions
from azure.cosmos.aio import CosmosClient as AsyncCosmosClient
from azure.cosmos.partition_key import PartitionKey
from ..core.config.rag_config import config
from azure.identity.aio import DefaultAzureCredential
from ..core.models.rag_models import (
    Conversation,
    ConversationSummary,
    ConversationStatus,
)
from datetime import datetime, timezone

# Configure logging to reduce verbosity
logging.getLogger("azure.core.pipeline.policies.http_logging_policy").setLevel(
    logging.WARNING
)
logging.getLogger("azure.cosmos.retry_policy").setLevel(logging.WARNING)
logging.getLogger("azure").setLevel(logging.WARNING)


def serialize_datetime_fields(data: dict) -> dict:
    """Convert datetime objects to ISO format strings with UTC 'Z' suffix recursively"""
    if isinstance(data, dict):
        result = {}
        for key, value in data.items():
            if isinstance(value, datetime):
                # Add 'Z' suffix if no timezone info (indicating UTC)
                result[key] = value.isoformat() + ("Z" if value.tzinfo is None else "")
            elif isinstance(value, dict):
                result[key] = serialize_datetime_fields(value)
            elif isinstance(value, list):
                result[key] = [
                    (
                        serialize_datetime_fields(item)
                        if isinstance(item, dict)
                        else (
                            (item.isoformat() + ("Z" if item.tzinfo is None else ""))
                            if isinstance(item, datetime)
                            else item
                        )
                    )
                    for item in value
                ]
            else:
                result[key] = value
        return result
    return data


class CosmosDB:
    """
    Azure Cosmos DB manager for conversation storage.
    Implements both synchronous and asynchronous operations.
    Supports both Azure credential authentication and key-based authentication.
    """

    def __init__(self, credential=None):
        """Initialize CosmosDB with shared credential for optimal connection pooling"""
        self.endpoint = config.azure_cosmos_endpoint
        self.database_name = config.azure_cosmos_database_name
        self.container_name = config.azure_cosmos_container_name

        # Use shared credential for optimal connection pooling
        from ..core.azure_credentials import get_shared_azure_credential

        self.credential = credential or get_shared_azure_credential()

        # Create and reuse a single async client for the app lifetime
        self.async_client = AsyncCosmosClient(self.endpoint, credential=self.credential)
        logging.info(
            f"Using credential {type(self.credential).__name__} for Cosmos DB authentication."
        )

    async def init_database(self):
        """Initialize database and container if they don't exist"""
        # Use the persistent async_client
        client = self.async_client
        # Create database if it doesn't exist
        database = await client.create_database_if_not_exists(id=self.database_name)
        # Create container with partition key if it doesn't exist
        await database.create_container_if_not_exists(
            id=self.container_name, partition_key=PartitionKey(path="/user_id")
        )
        logging.info(
            f"Database {self.database_name} and container {self.container_name} initialized"
        )

    async def create_conversation(self, conversation: Conversation) -> Conversation:
        """Create a new conversation"""
        client = self.async_client
        container = client.get_database_client(self.database_name).get_container_client(
            self.container_name
        )

        # Convert to dict and ensure datetime serialization
        conversation_dict = conversation.model_dump()
        conversation_dict = serialize_datetime_fields(conversation_dict)

        result = await container.create_item(body=conversation_dict)
        return Conversation(**result)

    async def get_conversation(
        self, conversation_id: str, user_id: str
    ) -> Optional[Conversation]:
        """Retrieve a conversation by ID and user_id"""
        client = self.async_client
        container = client.get_database_client(self.database_name).get_container_client(
            self.container_name
        )
        try:
            result = await container.read_item(conversation_id, partition_key=user_id)
            return Conversation(**result)
        except exceptions.CosmosResourceNotFoundError:
            return None

    async def update_conversation(self, conversation: Conversation) -> Conversation:
        """Update an existing conversation"""
        client = self.async_client
        container = client.get_database_client(self.database_name).get_container_client(
            self.container_name
        )

        # Convert to dict and ensure datetime serialization
        conversation_dict = conversation.model_dump()
        conversation_dict = serialize_datetime_fields(
            conversation_dict
        )  # Use upsert to update existing item without specifying partition_key
        result = await container.upsert_item(body=conversation_dict)
        return Conversation(**result)

    async def list_conversations(
        self, user_id: str, status: Optional[ConversationStatus] = None, limit: int = 20
    ) -> List[ConversationSummary]:
        """List conversations for a user with optional filtering"""
        client = self.async_client
        container = client.get_database_client(self.database_name).get_container_client(
            self.container_name
        )
        # Build query based on parameters
        query = (
            "SELECT c.id, c.user_id, c.title, c.status, "
            "IS_DEFINED(c.total_tokens) ? c.total_tokens : 0 as total_tokens, "
            "c.updated_at as last_message_at, ARRAY_LENGTH(c.messages) as message_count, "
            "c.associated_files, "
            "(ARRAY_LENGTH(c.associated_files) > 0) as has_files, "
            "ARRAY_LENGTH(c.associated_files) as file_count "
            "FROM c WHERE c.user_id = @user_id"
        )
        params = [dict(name="@user_id", value=user_id)]

        if status:
            query += " AND c.status = @status"
            params.append(dict(name="@status", value=status))

        query += " ORDER BY c.updated_at DESC OFFSET 0 LIMIT @limit"
        params.append(dict(name="@limit", value=limit))

        results = []
        async for item in container.query_items(
            query=query,
            parameters=params,
        ):
            results.append(ConversationSummary(**item))
        return results

    async def delete_conversation(self, conversation_id: str, user_id: str) -> None:
        """Delete (archive) a conversation"""
        client = self.async_client
        container = client.get_database_client(self.database_name).get_container_client(
            self.container_name
        )
        try:
            await container.delete_item(item=conversation_id, partition_key=user_id)
        except exceptions.CosmosResourceNotFoundError:
            # If conversation doesn't exist, consider it already deleted
            pass

    async def close(self):
        """Close async client to avoid unclosed session warnings."""
        try:
            if hasattr(self.async_client, "close"):
                await self.async_client.close()
            # Note: Don't close shared credential here - it's managed centrally
            # The shared credential will be closed during app shutdown
        except Exception as e:
            logging.error(f"CosmosDB close failed: {str(e)}")
