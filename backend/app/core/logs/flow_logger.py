"""
Flow Logger Utilities
Shared logging utilities for consistent flow tracing across the RAG application.
Provides standardized logging for: login → conversation → file upload → RAG queries
"""

import time
from typing import Optional, Any, Dict
from .rag_logs import get_logger

# Module-level logger
logger = get_logger(__name__)


def log_flow_event(
    event: str, user_id: str, level: str = "info", source: str = None, **context
):
    """Log flow events with consistent format for tracing"""
    if source:
        context["source_module"] = source
    log_func = getattr(logger, level)
    log_func(f"flow_{event}", user_id=user_id, **context)


def log_operation_timing(
    operation: str,
    user_id: str,
    duration_ms: float,
    success: bool = True,
    source: str = None,
    **context,
):
    """Log operation completion with timing"""
    if source:
        context["source_module"] = source
    level = "info" if success else "error"
    log_func = getattr(logger, level)
    log_func(
        f"operation_{operation}_{'completed' if success else 'failed'}",
        user_id=user_id,
        duration_ms=round(duration_ms, 2),
        **context,
    )


def conditional_log_files(
    file_ids: Optional[list], user_id: str, operation: str, source: str = None
):
    """Conditionally log file information only when files are present"""
    if file_ids:
        log_context = {
            "user_id": user_id,
            "file_count": len(file_ids),
            "files": file_ids[:3] if len(file_ids) > 3 else file_ids,  # Limit log size
        }
        if source:
            log_context["source_module"] = source
        logger.debug(f"{operation}_with_files", **log_context)


def log_sse_milestone(milestone: str, user_id: str, source: str = None, **context):
    """Log key Server-Sent Events milestones for streaming operations"""
    if source:
        context["source_module"] = source
    logger.info(f"sse_{milestone}", user_id=user_id, **context)


def log_conversation_event(
    event_type: str,
    user_id: str,
    conversation_id: str = None,
    level: str = "info",
    source: str = None,
    **context,
):
    """Log key conversation events (new conversation, user message, AI response)"""
    log_context = {"user_id": user_id}
    if conversation_id:
        log_context["conversation_id"] = conversation_id
    if source:
        log_context["source_module"] = source
    log_context.update(context)

    log_func = getattr(logger, level)
    log_func(f"conversation_{event_type}", **log_context)


def log_message_exchange(
    user_id: str,
    conversation_id: str,
    is_new_conversation: bool = False,
    source: str = None,
    **context,
):
    """Log user/AI message exchange milestone without message content"""
    exchange_context = {
        "user_id": user_id,
        "conversation_id": conversation_id,
        "is_new_conversation": is_new_conversation,
    }
    if source:
        exchange_context["source_module"] = source
    exchange_context.update(context)

    logger.info("message_exchange_completed", **exchange_context)


def log_batch_operation(
    operation: str,
    user_id: str,
    total_items: int,
    successful_items: int,
    duration_ms: float,
    source: str = None,
    **context,
):
    """Log batch operations with summary metrics"""
    success_rate = (successful_items / total_items * 100) if total_items > 0 else 0
    batch_context = {
        "user_id": user_id,
        "total_items": total_items,
        "successful_items": successful_items,
        "failed_items": total_items - successful_items,
        "success_rate": f"{success_rate:.1f}%",
        "duration_ms": round(duration_ms, 2),
    }
    if source:
        batch_context["source_module"] = source
    batch_context.update(context)

    logger.info(f"batch_{operation}_completed", **batch_context)


def log_frontend_correlated_event(
    event: str,
    user_id: str,
    frontend_event: dict = None,
    level: str = "info",
    source: str = None,
    **context,
):
    """Log events with frontend correlation context"""
    if frontend_event:
        # Extract useful frontend context
        context.update(
            {
                "frontend_event_type": frontend_event.get("event_type"),
                "frontend_component": frontend_event.get("component"),
                "frontend_session_id": frontend_event.get("session_id"),
                "frontend_timestamp": frontend_event.get("timestamp"),
                "frontend_url": frontend_event.get("url"),
            }
        )

    if source:
        context["source_module"] = source

    log_func = getattr(logger, level)
    log_func(f"flow_{event}", user_id=user_id, **context)


class FlowTracker:
    """Context manager for tracking operation flows with automatic timing"""

    def __init__(self, operation: str, user_id: str, source: str = None, **context):
        self.operation = operation
        self.user_id = user_id
        self.source = source
        self.context = context
        self.start_time = None

    def __enter__(self):
        self.start_time = time.time()
        log_flow_event(
            f"{self.operation}_start", self.user_id, source=self.source, **self.context
        )
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        duration_ms = (time.time() - self.start_time) * 1000
        success = exc_type is None

        if exc_type:
            # Add exception info to context for failed operations
            error_context = {**self.context, "error": str(exc_val)}
            log_operation_timing(
                self.operation,
                self.user_id,
                duration_ms,
                False,
                source=self.source,
                **error_context,
            )
        else:
            log_operation_timing(
                self.operation,
                self.user_id,
                duration_ms,
                True,
                source=self.source,
                **self.context,
            )

    def update_context(self, **new_context):
        """Update context during operation"""
        self.context.update(new_context)
