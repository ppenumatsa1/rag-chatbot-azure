"""
Shared Azure Credentials Management
Provides centralized credential management for optimal connection pooling and token caching.
"""

from azure.identity.aio import (
    DefaultAzureCredential,
    ManagedIdentityCredential,
    ClientSecretCredential,
)
from ..core.logs.rag_logs import get_logger
from ..core.config.rag_config import config

logger = get_logger(__name__)

# Single shared credential for all Azure services (except OpenAI which has its own)
_shared_azure_credential = None


def get_shared_azure_credential():
    """
    Get shared Azure credential instance for the entire application.
    This credential is used by:
    - SearchService (Azure Cognitive Search)
    - FileUploadService (Azure Blob Storage)
    - CosmosDB (Azure Cosmos DB)

    OpenAI service maintains its own credential with token provider.

    Returns:
        Azure credential instance (ManagedIdentityCredential or ClientSecretCredential)
    """
    global _shared_azure_credential
    if _shared_azure_credential is None:
        if config.use_managed_identity:
            logger.info("Environment is configured for Managed Identity")
            _shared_azure_credential = DefaultAzureCredential()
        else:
            logger.info("Environment is configured for ClientSecretCredential")
            _shared_azure_credential = DefaultAzureCredential()

        logger.info("Shared Azure credential initialized")
    return _shared_azure_credential


async def close_shared_azure_credential():
    """
    Close the shared Azure credential on application shutdown.
    Should only be called during app shutdown, not per request.
    """
    global _shared_azure_credential
    if _shared_azure_credential and hasattr(_shared_azure_credential, "close"):
        try:
            await _shared_azure_credential.close()
            logger.info("Shared Azure credential closed successfully")
        except Exception as e:
            logger.error("Failed to close shared Azure credential", error=str(e))
        finally:
            _shared_azure_credential = None
