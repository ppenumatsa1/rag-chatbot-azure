"""
Main Application Module
FastAPI application setup with middleware, routes, and authentication initialization.
"""

import os
import time
from typing import List, Dict, Any
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from pydantic import BaseModel
from .routes import rag_chat_router, rag_file_router
from .core.logs.rag_logs import get_logger
from .core.auth.jwt_auth import get_jwt_config
from .core.auth.user_context import get_user_context
from .services.chat.azure_client import credential as openai_credential
from .services.rag_file_upload_service import FileUploadService
from .core.config.rag_config import config

logger = get_logger(__name__)

# Create FastAPI application
app = FastAPI(
    title="RAG Chatbot API",
    description="API for multi-turn conversations using Azure OpenAI with Microsoft Entra ID authentication",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Configure CORS with environment-based origins
allowed_origins = config.allowed_origins


# Log models for frontend logging
class FrontendLog(BaseModel):
    """Model for individual frontend log entry"""

    level: str
    message: str
    timestamp: str
    context: Dict[str, Any] = {}


class LogBatch(BaseModel):
    """Model for batch of frontend logs"""

    logs: List[FrontendLog]


# Add Container Apps health check endpoint before middleware
@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint for Azure Container Apps"""
    return {
        "status": "healthy",
        "service": "rag-chatbot-backend",
        "version": "1.0.0",
        "environment": config.environment,
    }


# Frontend logs endpoint
@app.post("/logs", tags=["Logging"])
async def receive_frontend_logs(log_batch: LogBatch):
    """
    Receive and process logs from frontend application.
    Logs are processed through the backend's structured logging system.
    """
    try:
        for log_entry in log_batch.logs:
            # Map frontend log levels to backend logger
            log_level = log_entry.level.lower()
            log_message = log_entry.message
            log_context = {
                "source": "frontend",
                "frontend_timestamp": log_entry.timestamp,
                **log_entry.context,
            }

            # Use the backend's structured logger
            if log_level == "error":
                logger.error(log_message, **log_context)
            elif log_level == "warn" or log_level == "warning":
                logger.warning(log_message, **log_context)
            elif log_level == "info":
                logger.info(log_message, **log_context)
            elif log_level == "debug":
                logger.debug(log_message, **log_context)
            else:
                logger.info(log_message, **log_context)

        return {"status": "success", "processed": len(log_batch.logs)}

    except Exception as e:
        logger.error("Failed to process frontend logs", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to process logs")


app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["*"],
)


# Request/Response logging middleware
class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware for logging all API requests and responses with structured data"""

    async def dispatch(self, request: Request, call_next):
        # Skip logging for OPTIONS requests (CORS preflight)
        if request.method == "OPTIONS":
            return await call_next(request)

        start_time = time.time()

        # Extract request context (simplified for key paths only)
        request_data = {
            "method": request.method,
            "path": request.url.path,
            "client_ip": request.client.host if request.client else None,
        }  # Extract frontend event context if provided
        event_context = None
        frontend_event_header = request.headers.get("x-frontend-event")
        if frontend_event_header:
            try:
                import json

                event_context = json.loads(frontend_event_header)
            except (json.JSONDecodeError, TypeError):
                # If parsing fails, store as string for debugging
                event_context = {
                    "raw_header": frontend_event_header,
                    "parse_error": True,
                }

        if event_context:
            request_data["frontend_event"] = event_context

        # Only log for non-health check endpoints
        if not request.url.path.startswith(("/health", "/docs", "/openapi.json")):
            logger.info("API request received", **request_data)

        # Process request
        try:
            response = await call_next(request)
            duration = time.time() - start_time

            # Log successful response (only for important endpoints)
            if not request.url.path.startswith(("/health", "/docs", "/openapi.json")):
                logger.info(
                    "API request completed",
                    method=request.method,
                    path=request.url.path,
                    status_code=response.status_code,
                    duration_ms=round(duration * 1000, 2),
                    frontend_event=event_context,
                )

            return response

        except Exception as e:
            duration = time.time() - start_time

            # Always log failed responses
            logger.error(
                "API request failed",
                method=request.method,
                path=request.url.path,
                duration_ms=round(duration * 1000, 2),
                error=str(e),
                frontend_event=event_context,
            )
            raise


# Add the logging middleware to the application
app.add_middleware(RequestLoggingMiddleware)

# Include routers
app.include_router(rag_chat_router.router)
app.include_router(rag_file_router.router)

# Global service instances (will be initialized with shared credential in startup)
file_upload_service = None
cosmos_db_instance = None
search_service_instance = None
chat_service_instance = None


@app.on_event("startup")
async def startup_event():
    """Initialize services on startup with shared credential"""
    global file_upload_service, cosmos_db_instance, search_service_instance, chat_service_instance
    try:
        # Initialize shared credential first
        from .core.azure_credentials import get_shared_azure_credential

        shared_credential = get_shared_azure_credential()
        logger.info("Shared Azure credential initialized")

        # Initialize services with shared credential
        file_upload_service = FileUploadService(credential=shared_credential)
        logger.info("File upload service initialized with shared credential")

        # Import and initialize CosmosDB with shared credential
        from .db.rag_db import CosmosDB

        cosmos_db_instance = CosmosDB(credential=shared_credential)
        # Update module-level instance for backward compatibility
        import app.db.rag_db as rag_db_module

        rag_db_module.cosmos_db = cosmos_db_instance
        logger.info("CosmosDB initialized with shared credential")
        # Initialize SearchService with shared credential
        from .services.rag_search_service import SearchService

        search_service_instance = SearchService(credential=shared_credential)
        # Update module-level instance for backward compatibility
        import app.services.rag_search_service as search_service_module

        search_service_module.search_service = search_service_instance
        logger.info("Search service initialized with shared credential")

        # Initialize ChatService with shared services
        from .services.rag_chat_service import ChatService

        chat_service_instance = ChatService(
            search_service=search_service_instance,
            cosmos_db=cosmos_db_instance,
            file_service=file_upload_service,
        )
        # Update module-level instance for backward compatibility
        import app.services.rag_chat_service as chat_service_module

        chat_service_module.chat_service = chat_service_instance
        logger.info("Chat service initialized with shared services")

        # Initialize authentication configuration
        try:
            jwt_config = get_jwt_config()
            logger.info(
                "JWT authentication configuration loaded",
                audience=jwt_config.audience,
                algorithm=jwt_config.algorithm,
            )
        except Exception as e:
            logger.error("Failed to load JWT configuration", error=str(e))
            raise

        # Initialize user context
        user_context = get_user_context()
        stats = await user_context.get_stats()
        logger.info("User context initialized", **stats)

        # Initialize Cosmos DB
        await cosmos_db_instance.init_database()
        logger.info("Database initialized successfully")

        # Initialize search index (no need to create a default index at startup)
        logger.info("Search service ready for user-specific index creation")

        logger.info("Application startup completed successfully")

    except Exception as e:
        logger.error("Failed to initialize services", error=str(e))
        raise


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup persistent connections on shutdown using centralized pattern."""
    try:  # Close all service instances using their dedicated close methods
        if chat_service_instance and hasattr(chat_service_instance, "close"):
            await chat_service_instance.close()
            logger.info("Closed chat service")

        if search_service_instance and hasattr(search_service_instance, "close"):
            await search_service_instance.close()
            logger.info("Closed search service")

        if file_upload_service and hasattr(file_upload_service, "close"):
            await file_upload_service.close()
            logger.info("Closed file upload service")

        if cosmos_db_instance and hasattr(cosmos_db_instance, "close"):
            await cosmos_db_instance.close()
            logger.info("Closed CosmosDB service")

        # Close OpenAI credential (it manages its own instance)
        if hasattr(openai_credential, "close"):
            await openai_credential.close()
            logger.info("Closed OpenAI credential")

        # Finally, close the shared credential
        from .core.azure_credentials import close_shared_azure_credential

        await close_shared_azure_credential()
        logger.info("Closed shared Azure credential")

    except Exception as e:
        logger.error("Shutdown cleanup failed", error=str(e))


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions with detailed logging"""
    logger.warning(
        "HTTP exception occurred",
        status_code=exc.status_code,
        detail=exc.detail,
        path=str(request.url.path),
        method=request.method,
    )

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "status": "error",
            "message": exc.detail,
            "path": str(request.url.path),
        },
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle general exceptions with comprehensive logging"""
    logger.error(
        "Unhandled exception",
        error=str(exc),
        error_type=type(exc).__name__,
        path=str(request.url.path),
        method=request.method,
    )

    return JSONResponse(
        status_code=500,
        content={
            "status": "error",
            "message": "Internal server error",
            "path": str(request.url.path),
        },
    )


@app.get("/")
async def root():
    """Root endpoint with authentication status"""
    return {
        "message": "Welcome to the RAG Chatbot API",
        "version": "1.0.0",
        "authentication": "Microsoft Entra ID",
        "docs": "/docs",
    }
