"""
RAG Configuration Module
Centralized configuration management for the RAG chatbot system.
Supports Azure services integration with security best practices.
"""

import os
from pathlib import Path
from typing import Optional, List
from pydantic_settings import BaseSettings
from pydantic import Field, validator
from azure.identity.aio import (
    DefaultAzureCredential as AsyncDefaultAzureCredential,
    ManagedIdentityCredential as AsyncManagedIdentityCredential,
    AzureCliCredential as AsyncAzureCliCredential,
)


class RagConfig(BaseSettings):
    """
    Configuration settings for the RAG chatbot system.
    Uses environment variables with fallback defaults for development.
    """  # Application settings

    app_name: str = Field(default="RAG Chatbot", alias="APP_NAME")
    debug: bool = Field(default=False, alias="DEBUG")
    # Note: SECRET_KEY not needed for Microsoft Entra ID authentication
    # secret_key: str = Field(..., alias="SECRET_KEY")

    # CORS Configuration - Support multiple origins for Container Apps
    allowed_origins: str = Field(
        default="http://localhost:3000", alias="ALLOWED_ORIGINS"
    )  # JWT Token Validation Configuration (For FastAPI JWT validation only)
    jwt_azure_client_id: str = Field(..., alias="JWT_AZURE_CLIENT_ID")
    jwt_azure_tenant_id: str = Field(..., alias="JWT_AZURE_TENANT_ID")
    jwt_azure_client_secret: str = Field(..., alias="JWT_AZURE_CLIENT_SECRET")
    jwt_azure_audience: str = Field(..., alias="JWT_AZURE_AUDIENCE")

    # Multi-tenant support configuration
    enable_multi_tenant: bool = Field(default=True, alias="ENABLE_MULTI_TENANT")

    # Optional: Future tenant allowlist support (empty = allow all tenants)
    allowed_tenant_ids: Optional[List[str]] = Field(
        default=None, alias="ALLOWED_TENANT_IDS"
    )

    # JWT Configuration
    jwt_issuer: str = Field(..., alias="JWT_ISSUER")
    jwks_uri: str = Field(..., alias="JWKS_URI")
    jwt_algorithm: str = Field(default="RS256", alias="JWT_ALGORITHM")
    jwt_leeway: int = Field(default=10, alias="JWT_LEEWAY")

    # Azure OpenAI configuration
    azure_openai_endpoint: str = Field(..., alias="AZURE_OPENAI_ENDPOINT")
    azure_openai_key: Optional[str] = Field(default=None, alias="AZURE_OPENAI_API_KEY")
    azure_openai_api_version: str = Field(
        default="2024-12-01-preview", alias="AZURE_OPENAI_API_VERSION"
    )
    azure_openai_deployment_name_gpt4o_mini: str = Field(
        default="gpt-4o-mini", alias="AZURE_OPENAI_DEPLOYMENT_GPT4O_MINI"
    )
    azure_openai_deployment_name_gpt4o: str = Field(
        default="gpt-4o", alias="AZURE_OPENAI_DEPLOYMENT_GPT4O"
    )  # Toggle for authentication method: use managed identity vs default credential (local dev uses DefaultAzureCredential)
    use_managed_identity: bool = Field(default=True, alias="USE_MANAGED_IDENTITY")

    # User-Assigned Managed Identity Client ID
    azure_client_id_managed_identity: Optional[str] = Field(
        default=None, alias="AZURE_CLIENT_ID_MANAGED_IDENTITY"
    )

    # Azure Cosmos DB configuration
    azure_cosmos_endpoint: str = Field(..., alias="AZURE_COSMOS_ENDPOINT")
    azure_cosmos_key: Optional[str] = Field(default=None, alias="AZURE_COSMOS_KEY")
    azure_cosmos_database_name: str = Field(
        default="rag_chatbot", alias="AZURE_COSMOS_DATABASE_NAME"
    )
    azure_cosmos_container_name: str = Field(
        default="conversations", alias="AZURE_COSMOS_CONTAINER_NAME"
    )
    # Azure Blob Storage configuration
    azure_storage_account_url: str = Field(..., alias="AZURE_STORAGE_ACCOUNT_URL")
    azure_storage_container_name: str = Field(..., alias="AZURE_STORAGE_CONTAINER_NAME")
    azure_storage_max_concurrency: int = Field(
        default=4, alias="AZURE_STORAGE_MAX_CONCURRENCY"
    )
    azure_storage_chunk_size: int = Field(
        default=4 * 1024 * 1024, alias="AZURE_STORAGE_CHUNK_SIZE"
    )  # bytes

    # Azure Cognitive Search configuration
    azure_search_endpoint: str = Field(..., alias="AZURE_SEARCH_ENDPOINT")
    azure_search_service_name: Optional[str] = Field(
        default=None, alias="AZURE_SEARCH_SERVICE_NAME"
    )
    azure_search_index_name: str = Field(
        default="documents-index", alias="AZURE_SEARCH_INDEX_NAME"
    )

    # Text embedding configuration
    azure_openai_embedding_deployment: str = Field(
        default="text-embedding-ada-002", alias="AZURE_OPENAI_EMBEDDING_DEPLOYMENT"
    )  # Chunking configuration
    chunk_size: int = Field(default=400, alias="CHUNK_SIZE")  # tokens
    chunk_overlap: int = Field(default=40, alias="CHUNK_OVERLAP")  # tokens
    max_concurrent_embeddings: int = Field(default=5, alias="MAX_CONCURRENT_EMBEDDINGS")
    search_batch_size: int = Field(default=100, alias="SEARCH_BATCH_SIZE")

    # Chat configuration
    max_conversation_history: int = Field(default=20, alias="MAX_CONVERSATION_HISTORY")
    max_tokens_per_response: int = Field(default=1000, alias="MAX_TOKENS_PER_RESPONSE")
    temperature: float = Field(default=0.7, alias="TEMPERATURE")

    # Security and performance settings
    request_timeout: int = Field(default=30, alias="REQUEST_TIMEOUT")
    max_retry_attempts: int = Field(default=3, alias="MAX_RETRY_ATTEMPTS")

    # File upload settings
    max_file_size: int = Field(default=5 * 1024 * 1024, alias="MAX_FILE_SIZE")  # bytes
    file_chunk_size: int = Field(
        default=4 * 1024 * 1024, alias="FILE_CHUNK_SIZE"
    )  # bytes

    # Container Apps / Environment Configuration
    environment: str = Field(default="development", alias="ENVIRONMENT")
    port: int = Field(default=8000, alias="PORT")
    host: str = Field(default="0.0.0.0", alias="HOST")  # Container Apps require 0.0.0.0

    @validator("allowed_origins")
    def parse_allowed_origins(cls, v):
        """Parse comma-separated origins for CORS"""
        if isinstance(v, str):
            # Split by comma and strip whitespace for Container Apps environment
            origins = [origin.strip() for origin in v.split(",")]
            return origins
        return v if isinstance(v, list) else [v]

    @validator("allowed_tenant_ids")
    def parse_tenant_ids(cls, v):
        """Parse comma-separated tenant IDs into a list."""
        if isinstance(v, str):
            return [tid.strip() for tid in v.split(",") if tid.strip()]
        return v

    @validator("use_managed_identity", pre=True)
    def parse_boolean(cls, v):
        """Parse boolean values from strings."""
        if isinstance(v, str):
            return v.lower() in ("true", "1", "yes", "on")
        return v

    model_config = {
        "env_file": str(Path(__file__).parent.parent.parent.parent / ".env.local"),
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
        "extra": "allow",
        "protected_namespaces": (),
    }


# Global configuration instance
config = RagConfig()
