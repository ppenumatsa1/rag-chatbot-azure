"""
Initializes and exposes a singleton Azure OpenAI async client.
Uses managed identity when configured, falls back to DefaultAzureCredential for local development.
"""

from openai import AsyncAzureOpenAI
from azure.identity.aio import DefaultAzureCredential
from azure.identity.aio import get_bearer_token_provider
from ...core.config.rag_config import config


# Use DefaultAzureCredential (async) wrapped as a bearer token provider for Azure OpenAI
credential = DefaultAzureCredential()
token_provider = get_bearer_token_provider(
    credential, "https://cognitiveservices.azure.com/.default"
)
client = AsyncAzureOpenAI(
    azure_endpoint=config.azure_openai_endpoint,
    api_version=config.azure_openai_api_version,
    api_key=None,
    azure_ad_token_provider=token_provider,
    max_retries=3,
    timeout=30.0,
)
