"""
Handles streaming chat completions via Azure OpenAI.
"""

from typing import AsyncGenerator, Dict, Any
from datetime import datetime
from .azure_client import client as chat_client
from ...core.config.rag_config import config
from ...core.logs.rag_logs import get_logger
from ...core.models.rag_models import ChatMessage, MessageRole
import re
import asyncio

logger = get_logger(__name__)


def fix_markdown_formatting(content: str) -> str:
    """Fix common markdown formatting issues in AI responses"""
    if not content:
        return content
    content = re.sub(r"^(\d+\.)([^\s])", r"\1 \2", content, flags=re.MULTILINE)
    content = re.sub(r"^(#{1,6})([^\s#])", r"\1 \2", content, flags=re.MULTILINE)
    content = re.sub(r"\*\*([^*]+)\*\*", r"**\1**", content)
    content = re.sub(r"\*([^*]+)\*", r"*\1*", content)
    return content


async def stream_chat_completion(
    messages: list[dict], deployment: str
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Streams assistant response deltas and yields event dicts.
    """
    try:
        # Use native async streaming with AsyncAzureOpenAI
        stream = await chat_client.chat.completions.create(
            model=deployment,
            messages=messages,
            max_tokens=config.max_tokens_per_response,
            temperature=config.temperature,
            stream=True,
        )

        full_content = ""
        async for chunk in stream:
            if hasattr(chunk, "choices") and chunk.choices:
                delta = chunk.choices[0].delta
                if hasattr(delta, "content") and delta.content:
                    full_content += delta.content
                    yield {
                        "type": "content_delta",
                        "data": {"delta": delta.content, "full_content": full_content},
                    }

        formatted = fix_markdown_formatting(full_content)
        yield {"type": "assistant_complete", "data": {"final_content": formatted}}

    except Exception as e:
        logger.error("streaming_error", error=str(e))
        yield {"type": "error", "data": {"message": str(e)}}
