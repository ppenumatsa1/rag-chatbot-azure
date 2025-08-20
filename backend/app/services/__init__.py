"""Services initialization module."""

from .rag_search_service import SearchService

# Initialize singleton instances
search_service = SearchService()

# Export the instances
__all__ = ["search_service"]
