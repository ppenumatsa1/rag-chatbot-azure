# Backend - RAG Chatbot Azure

This directory contains the FastAPI backend for the RAG Chatbot Azure project. It provides secure APIs for chat, file upload, document search, and integrates with Azure services (OpenAI, AI Search, Cosmos DB, Blob Storage).

## Setup Instructions

1. **Environment Variables**
   - Copy `.env.example` to `.env.local` and fill in required Azure credentials and secrets.
   - Before starting the server locally, ensure your shell session is using the service principal credentials from `.env.local`. For PowerShell, run:
     ```powershell
     $env:AZURE_CLIENT_ID="<your-service-principal-client-id>"
     $env:AZURE_CLIENT_SECRET="<your-service-principal-client-secret>"
     $env:AZURE_TENANT_ID="<your-tenant-id>"
     $env:USE_MANAGED_IDENTITY="False"
     ```
   - This ensures the backend uses the correct Azure credentials and avoids authentication errors with Cosmos DB and other services.
2. **Install Dependencies**
   ```sh
   pip install -r requirements.txt
   ```
3. **Run Locally**
   ```sh
   uvicorn app.main:app --reload
   ```
   Or use Docker:
   ```sh
   docker build -t rag-backend .
   docker run -p 8000:8000 --env-file .env.local rag-backend
   ```
4. **API Docs**
   - Visit [http://localhost:8000/docs](http://localhost:8000/docs) for interactive Swagger UI.

## Features

- Microsoft Entra authentication & JWT validation
- Chat endpoints (multi-turn, file-based)
- File upload & processing (PDF, text)
- Azure AI Search integration
- Cosmos DB for chat history
- Modular codebase: routes, services, schemas, models

## Azure Integration

- Configure Azure resources in `.env.local`
- Use Bicep/azd scripts in `infra/` for deployment

## Development

- All code in `app/` folder
- Logging in `app/core/logs/`
- Error handling in `app/core/exceptions/`

## Contributing

See root [README.md](../README.md) for project overview and contribution guidelines.
