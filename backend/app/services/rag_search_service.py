# RAG File Index Service
# This module will contain file indexing logic for search

import os
import re
import asyncio
import hashlib
import logging
from datetime import datetime, date
from typing import List, Dict, Any, Optional, AsyncGenerator
from io import BytesIO

import tiktoken
from pdfminer.high_level import extract_text_to_fp
from pdfminer.layout import LAParams
from azure.storage.blob.aio import BlobServiceClient
from azure.search.documents.aio import SearchClient
from azure.search.documents.models import IndexingResult
from azure.search.documents.aio import SearchIndexingBufferedSender
from azure.search.documents.indexes.aio import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex,
    SimpleField,
    SearchableField,
    VectorSearch,
    VectorSearchProfile,
    HnswAlgorithmConfiguration,
    VectorSearchAlgorithmKind,
    SearchField,
    SearchFieldDataType,
)
from azure.core.credentials import AzureKeyCredential
from azure.identity.aio import DefaultAzureCredential
from openai import AsyncAzureOpenAI

from ..core.config.rag_config import config
from ..core.logs.rag_logs import get_logger
from ..core.schemas.rag_search_service_schema import (
    DocumentChunk,
    ChunkingResult,
    IndexingResult,
    ProcessFilesRequest,
    SearchIndexStatus,
)

# Suppress verbose HTTP request logging from OpenAI/httpx
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("openai").setLevel(logging.WARNING)

logger = get_logger(__name__)


class SearchService:
    """
    RAG Search Service for document processing and indexing.
    Handles file download, parsing, chunking, embedding, and search index management.
    """

    def __init__(self, credential=None):
        """Initialize search service with Azure clients"""
        logger.info("initializing_search_service", source=__name__)

        # Use shared credential for optimal connection pooling
        from ..core.azure_credentials import get_shared_azure_credential

        self.credential = credential or get_shared_azure_credential()

        # Initialize Azure Storage client (long-lived)
        self.blob_service_client = BlobServiceClient(
            account_url=config.azure_storage_account_url,
            credential=self.credential,
        )
        self.container_client = self.blob_service_client.get_container_client(
            config.azure_storage_container_name
        )

        # Initialize Azure Search index client (long-lived)
        self.search_index_client = SearchIndexClient(
            endpoint=config.azure_search_endpoint,
            credential=self.credential,
        )

        # Initialize Azure OpenAI client for embeddings (reuse existing pattern)
        from .chat.azure_client import client as openai_client

        self.openai_client = openai_client

        # Initialize tokenizer for chunking
        self.tokenizer = tiktoken.get_encoding("cl100k_base")

        # Client caching for better performance
        self._search_clients = {}  # Cache SearchClient instances by index name
        self.index_name = None

    def get_search_client(self, index_name: str) -> SearchClient:
        """
        Get cached SearchClient for the specified index.
        Creates and caches new client if not already cached.
        """
        if index_name not in self._search_clients:
            self._search_clients[index_name] = SearchClient(
                endpoint=config.azure_search_endpoint,
                index_name=index_name,
                credential=self.credential,
            )
        return self._search_clients[index_name]

    def _get_index_name(self, username: str) -> str:
        # Create a permanent index for each user
        return f"user_{username}_index"

    async def ensure_search_index(self, username: str) -> SearchIndexStatus:
        """
        Ensure search index exists with proper schema for the given username.
        """
        self.index_name = self._get_index_name(username)
        search_client = self.get_search_client(self.index_name)
        logger.debug(
            "ensuring_search_index", index_name=self.index_name, source=__name__
        )

        try:
            # Check if index exists
            try:
                existing_index = await self.search_index_client.get_index(
                    self.index_name
                )
                logger.debug(
                    "search_index_exists", index_name=self.index_name
                )  # Get document count
                search_results = await search_client.search(
                    search_text="*", select=["id"], top=1, include_total_count=True
                )
                total_count = await search_results.get_count() or 0

                return SearchIndexStatus(
                    index_name=self.index_name,
                    exists=True,
                    document_count=total_count,
                    created_date=datetime.utcnow(),
                )

            except Exception:
                # Index doesn't exist, create it
                logger.info("creating_search_index", index_name=self.index_name)

                # Define vector search configuration
                vector_search = VectorSearch(
                    profiles=[
                        VectorSearchProfile(
                            name="default-vector-profile",
                            algorithm_configuration_name="default-hnsw-config",
                        )
                    ],
                    algorithms=[
                        HnswAlgorithmConfiguration(
                            name="default-hnsw-config",
                            kind=VectorSearchAlgorithmKind.HNSW,
                            parameters={
                                "m": 4,
                                "ef_construction": 400,
                                "ef_search": 500,
                                "metric": "cosine",
                            },
                        )
                    ],
                )

                # Define index fields
                fields = [
                    SimpleField(name="id", type=SearchFieldDataType.String, key=True),
                    SearchableField(
                        name="user_id", type=SearchFieldDataType.String, filterable=True
                    ),
                    SearchableField(
                        name="file_name",
                        type=SearchFieldDataType.String,
                        filterable=True,
                    ),
                    SimpleField(
                        name="file_date",
                        type=SearchFieldDataType.DateTimeOffset,
                        filterable=True,
                    ),
                    SimpleField(
                        name="updated_date",
                        type=SearchFieldDataType.DateTimeOffset,
                        filterable=True,
                    ),
                    SimpleField(
                        name="chunk_index",
                        type=SearchFieldDataType.Int32,
                        filterable=True,
                    ),
                    SearchableField(name="content", type=SearchFieldDataType.String),
                    SearchField(
                        name="content_vector",
                        type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                        vector_search_dimensions=1536,
                        vector_search_profile_name="default-vector-profile",
                    ),
                    SimpleField(
                        name="blob_name",
                        type=SearchFieldDataType.String,
                        filterable=True,
                    ),
                    SimpleField(
                        name="original_filename",
                        type=SearchFieldDataType.String,
                        filterable=True,
                    ),
                    SimpleField(
                        name="content_hash",
                        type=SearchFieldDataType.String,
                        filterable=True,
                    ),
                ]

                # Try to create or update the index (idempotent)
                logger.info(
                    "creating_or_updating_search_index", index_name=self.index_name
                )
                index = SearchIndex(
                    name=self.index_name,
                    fields=fields,
                    vector_search=vector_search,
                )
                await self.search_index_client.create_or_update_index(index)
                logger.info(
                    "search_index_created_or_updated", index_name=self.index_name
                )  # Get document count after (re)creation
                search_results = await search_client.search(
                    search_text="*", select=["id"], top=1, include_total_count=True
                )
                total_count = await search_results.get_count() or 0

                return SearchIndexStatus(
                    index_name=self.index_name,
                    exists=True,
                    document_count=total_count,
                    created_date=datetime.utcnow(),
                )
        except Exception as e:
            logger.error("ensure_search_index_failed", error=str(e), source=__name__)
            raise

    async def process_files_for_user(
        self, request: ProcessFilesRequest
    ) -> IndexingResult:
        """
        Main orchestration method to process uploaded files.
        Downloads, parses, chunks, embeds, and indexes files.
        """
        start_time = datetime.utcnow()

        logger.debug(
            "processing_files_for_user",
            user_id=request.user_id,
            file_count=len(request.successful_uploads),
            source=__name__,
        )

        try:
            # Ensure search index exists for this user
            await self.ensure_search_index(request.user_id)

            # Process each file
            chunking_results = []
            all_chunks = []

            for upload_result in request.successful_uploads:
                blob_name = upload_result["blob_name"]
                original_filename = upload_result["original_filename"]

                # Process single file
                file_chunks, chunking_result = await self._process_single_file(
                    request.user_id, blob_name, original_filename
                )

                chunking_results.append(chunking_result)
                all_chunks.extend(file_chunks)

            # Index all chunks in batches
            successful_chunks, failed_chunks = await self._index_chunks_in_batches(
                all_chunks
            )

            # Calculate total duration
            end_time = datetime.utcnow()
            total_duration = (end_time - start_time).total_seconds() * 1000

            # Determine status
            status = "success"
            if failed_chunks > 0:
                status = "partial_success" if successful_chunks > 0 else "failure"

            result = IndexingResult(
                status=status,
                total_chunks=len(all_chunks),
                successful_chunks=successful_chunks,
                failed_chunks=failed_chunks,
                index_name=self.index_name,
                processing_duration_ms=total_duration,
                chunking_results=chunking_results,
            )

            logger.debug(
                "processing_completed",
                user_id=request.user_id,
                status=status,
                total_chunks=len(all_chunks),
                successful_chunks=successful_chunks,
                source=__name__,
            )

            return result

        except Exception as e:
            logger.error(
                "process_files_failed",
                user_id=request.user_id,
                error=str(e),
                source=__name__,
            )
            raise

    async def _process_single_file(
        self, user_id: str, blob_name: str, original_filename: str
    ) -> tuple[List[DocumentChunk], ChunkingResult]:
        """Process a single file: download, parse, chunk, and embed"""
        file_start_time = datetime.utcnow()
        logger.debug("processing_single_file", blob_name=blob_name, source=__name__)

        try:
            # Download file content
            blob_client = self.container_client.get_blob_client(blob_name)
            blob_data = await blob_client.download_blob()
            content_bytes = await blob_data.readall()

            # Parse content based on file type
            if original_filename.lower().endswith(".pdf"):
                text_content = await self._parse_pdf_content(content_bytes)
            else:  # Assume text file
                text_content = content_bytes.decode("utf-8")

            # Create chunks
            chunks = self._create_text_chunks(text_content)

            # Create embeddings for chunks
            document_chunks = await self._create_document_chunks(
                user_id, blob_name, original_filename, chunks
            )

            # Calculate processing metrics
            file_end_time = datetime.utcnow()
            processing_duration = (
                file_end_time - file_start_time
            ).total_seconds() * 1000
            total_tokens = sum(len(self.tokenizer.encode(chunk)) for chunk in chunks)

            chunking_result = ChunkingResult(
                blob_name=blob_name,
                original_filename=original_filename,
                chunks_created=len(document_chunks),
                total_tokens=total_tokens,
                processing_duration_ms=processing_duration,
            )

            return document_chunks, chunking_result

        except Exception as e:
            logger.error(
                "process_single_file_failed",
                blob_name=blob_name,
                error=str(e),
                source=__name__,
            )
            raise

    async def _parse_pdf_content(self, content_bytes: bytes) -> str:
        """Parse PDF content using pdfminer.six"""
        try:
            output_string = BytesIO()
            with BytesIO(content_bytes) as input_file:
                extract_text_to_fp(
                    input_file,
                    output_string,
                    laparams=LAParams(boxes_flow=0.5, word_margin=0.1),
                    output_type="text",
                    codec=None,
                )

            text_content = output_string.getvalue().decode("utf-8")
            # Clean up text            text_content = re.sub(r"\s+", " ", text_content).strip()

            logger.debug(
                "pdf_parsing_complete",
                content_length=len(text_content),
                word_count=len(text_content.split()),
                has_content=bool(text_content.strip()),
                source=__name__,
            )

            return text_content

        except Exception as e:
            logger.error("pdf_parsing_failed", error=str(e))
            raise ValueError(f"Failed to parse PDF: {str(e)}")

    def _create_text_chunks(self, text: str) -> List[str]:
        """Create text chunks with specified token size and overlap"""
        if not text.strip():
            logger.warning("empty_text_for_chunking")
            return []  # Encode text to tokens
        tokens = self.tokenizer.encode(text)

        logger.debug(
            "text_tokenization_complete",
            total_tokens=len(tokens),
            chunk_size=config.chunk_size,
            chunk_overlap=config.chunk_overlap,
            source=__name__,
        )

        chunks = []
        start = 0

        while start < len(tokens):
            # Calculate end position
            end = min(start + config.chunk_size, len(tokens))

            # Extract chunk tokens
            chunk_tokens = tokens[start:end]

            # Decode back to text
            chunk_text = self.tokenizer.decode(chunk_tokens)

            # Clean and validate chunk
            chunk_text = chunk_text.strip()
            if chunk_text:
                chunks.append(chunk_text)
                logger.debug(
                    "chunk_created",
                    chunk_number=len(chunks),
                    chunk_start=start,
                    chunk_end=end,
                    chunk_tokens=len(chunk_tokens),
                    source=__name__,
                )

            # Move to next chunk with overlap
            if end >= len(tokens):
                break

            start = end - config.chunk_overlap
            if start < 0:
                start = 0

        logger.debug(
            "chunking_complete",
            total_chunks=len(chunks),
            input_tokens=len(tokens),
            average_chunk_size=(
                sum(len(self.tokenizer.encode(c)) for c in chunks) / len(chunks)
                if chunks
                else 0
            ),
            source=__name__,
        )

        return chunks

    async def _create_document_chunks(
        self,
        user_id: str,
        blob_name: str,
        original_filename: str,
        text_chunks: List[str],
    ) -> List[DocumentChunk]:
        """Create DocumentChunk objects with embeddings"""
        document_chunks = []

        # Create embeddings with concurrency control
        semaphore = asyncio.Semaphore(config.max_concurrent_embeddings)

        async def embed_chunk(chunk_text: str, chunk_index: int) -> DocumentChunk:
            async with semaphore:
                try:
                    # Generate embedding
                    response = await self.openai_client.embeddings.create(
                        model=config.azure_openai_embedding_deployment, input=chunk_text
                    )

                    embedding = response.data[0].embedding

                    # Create unique chunk ID, sanitize filename for key compliance
                    content_hash = hashlib.md5(chunk_text.encode()).hexdigest()
                    # Replace invalid key characters with underscore
                    safe_filename = re.sub(r"[^A-Za-z0-9_=\-]", "_", original_filename)
                    chunk_id = (
                        f"{user_id}_{safe_filename}_{chunk_index}_{content_hash[:8]}"
                    )

                    return DocumentChunk(
                        id=chunk_id,
                        user_id=user_id,
                        file_name=original_filename,
                        file_date=datetime.utcnow(),
                        updated_date=datetime.utcnow(),
                        chunk_index=chunk_index,
                        content=chunk_text,
                        content_vector=embedding,
                        metadata={
                            "blob_name": blob_name,
                            "original_filename": original_filename,
                            "content_hash": content_hash,
                        },
                    )

                except Exception as e:
                    logger.error(
                        "embedding_failed",
                        chunk_index=chunk_index,
                        error=str(e),
                        source=__name__,
                    )
                    raise  # Create embeddings for all chunks

        embedding_tasks = [
            embed_chunk(chunk, idx) for idx, chunk in enumerate(text_chunks)
        ]

        document_chunks = await asyncio.gather(
            *embedding_tasks
        )  # Log summary of embedding operation at DEBUG level (detailed progress)
        logger.debug(
            "embeddings_completed",
            total_chunks=len(document_chunks),
            total_vectors_created=len([c for c in document_chunks if c.content_vector]),
            embedding_model=config.azure_openai_embedding_deployment,
            source=__name__,
        )

        return document_chunks

    async def _index_chunks_in_batches(
        self, chunks: List[DocumentChunk], max_retries: int = 3
    ) -> tuple[int, int]:
        """
        Index document chunks using SearchIndexingBufferedSender for optimized batch processing
        Uses merge_or_upload_documents for upsert semantics.
        """
        successful = 0
        failed = 0

        # Validate input chunks
        if not chunks:
            logger.warning("no_chunks_to_index")
            return 0, 0

        logger.debug(
            "starting_buffered_indexing", total_chunks=len(chunks), source=__name__
        )

        try:
            # Use correct signature for SearchIndexingBufferedSender
            async with SearchIndexingBufferedSender(
                endpoint=config.azure_search_endpoint,
                index_name=self.index_name,
                credential=self.credential,
                max_retries=max_retries,
                initial_batch_action_count=10,  # Optimal batch size for Azure Search
                index_documents_batch_size=5_000_000_000,  # 5MB max batch size
                hooks=[self._on_batch_result],  # Hook for monitoring batch results
            ) as buffered_sender:
                for chunk in chunks:
                    try:
                        # Validate chunk vector before adding to batch
                        if (
                            not chunk.content_vector
                            or len(chunk.content_vector) != 1536
                        ):
                            logger.warning(
                                "invalid_embedding_vector",
                                chunk_id=chunk.id,
                                vector_length=(
                                    len(chunk.content_vector)
                                    if chunk.content_vector
                                    else 0
                                ),
                            )
                            failed += 1
                            continue

                        # Prepare document for indexing
                        doc = {
                            "id": chunk.id,
                            "user_id": chunk.user_id,
                            "file_name": chunk.file_name,
                            "file_date": chunk.file_date,
                            "updated_date": chunk.updated_date,
                            "chunk_index": chunk.chunk_index,
                            "content": chunk.content,
                            "content_vector": chunk.content_vector,
                            "blob_name": chunk.metadata.get("blob_name"),
                            "original_filename": chunk.metadata.get(
                                "original_filename"
                            ),
                            "content_hash": chunk.metadata.get("content_hash"),
                        }

                        # Use merge_or_upload_documents for upsert
                        await buffered_sender.merge_or_upload_documents([doc])
                        successful += 1
                    except Exception as e:
                        failed += 1
                        logger.error(
                            "document_upload_failed",
                            chunk_id=chunk.id,
                            error=str(e),
                            source=__name__,
                        )
                # Flush any remaining documents in the buffer after all uploads
                await buffered_sender.flush()

        except Exception as e:
            logger.error("batch_processing_failed", error=str(e))
            # Count any unprocessed chunks as failed
            failed += len(chunks) - (
                successful + failed
            )  # Log final indexing status at DEBUG level (detailed progress)
        logger.debug(
            "search_indexing_completed",
            indexing_status="success" if failed == 0 else "partial_success",
            total_chunks=len(chunks),
            successful_chunks=successful,
            failed_chunks=failed,
            success_rate=f"{(successful/len(chunks)*100):.1f}%" if chunks else "0%",
            source=__name__,
        )

        return successful, failed

    async def _on_batch_result(self, batch_results: List[IndexingResult]) -> None:
        """Handle indexing events from the buffered sender"""
        successful = sum(1 for r in batch_results if r.succeeded)
        failed = sum(1 for r in batch_results if not r.succeeded)

        # Only log batch results at DEBUG level - reduces noise
        logger.debug(
            "batch_processing_completed",
            total_documents=len(batch_results),
            successful=successful,
            failed=failed,
            source=__name__,
        )

        # Log detailed information about failures only
        for result in batch_results:
            if not result.succeeded:
                logger.warning(
                    "document_indexing_failed",
                    key=result.key,
                    status_code=result.status_code,
                    error_message=result.error_message,
                )

    async def close(self):
        """Close all async clients to avoid unclosed session warnings."""
        try:
            if hasattr(self.blob_service_client, "close"):
                await self.blob_service_client.close()
            if hasattr(self.search_index_client, "close"):
                await self.search_index_client.close()

            # Close all cached search clients
            for search_client in self._search_clients.values():
                if hasattr(search_client, "close"):
                    await search_client.close()
            self._search_clients.clear()

            # Note: Don't close shared credential here - it's managed centrally
            # The shared credential will be closed during app shutdown

            if hasattr(self.openai_client, "close"):
                await self.openai_client.close()
        except Exception as e:
            logger.error(
                "file_upload_service_close_failed", error=str(e), source=__name__
            )


# Module-level service instance for backward compatibility
# Will be initialized with shared credential in main.py
search_service = None
