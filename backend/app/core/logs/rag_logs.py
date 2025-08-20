"""
RAG Logging Module
Centralized logging configuration using structlog with JSON formatting.
"""

import sys
import json
import logging
import structlog
from datetime import datetime
from typing import Any, Dict


class DatetimeEncoder(json.JSONEncoder):
    """Custom JSON encoder for datetime objects"""

    def default(self, obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        return super().default(obj)


def setup_logging(log_level: str = "INFO") -> None:
    """
    Set up structured logging configuration
    Args:
        log_level: The logging level (default: INFO)
    """
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=log_level,
    )

    structlog.configure(
        processors=[
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            structlog.processors.TimeStamper(fmt="%Y-%m-%d %H:%M:%S.%f"),
            structlog.processors.StackInfoRenderer(),            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer(cls=DatetimeEncoder),
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> structlog.BoundLogger:
    """
    Get a logger instance with the given name
    Args:
        name: The name of the logger (usually __name__)
    Returns:
        A configured structlog logger instance
    """
    return structlog.get_logger(name)


# Configure default logging
setup_logging()
