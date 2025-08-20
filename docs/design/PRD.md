# Product Requirements Document (PRD)

## Overview
- **Product:** RAG Web Application (rag_chatbot_azure)
- **Purpose:** Provide both a multi-turn chat interface and file upload functionality integrated with Azure Open AI models (GPT 4o-mini & GPT-4o). The application supports two different types of chat interactions:
  1. **Multi-turn Chatbot:** Traditional conversational interactions that occur in a continuous dialogue with the AI.
  2. **Chatting Over Uploaded Files:** Chat interactions where the user can reference or ask questions about content from uploaded files (e.g., PDF files).

- **Deployment:** Containerized stack deployed via Docker Compose and hosted in Azure Container Apps.

## Objectives
- Deliver an MVP that supports:
  - **Multi-turn Chatbot Functionality** for general conversations.
  - **File Upload and File-based Chat Functionality** that enables discussions over the content extracted from files.
- Enable secure authentication (frontend using Microsoft Entra) with backend authorization.
- Persist chat conversations in an **Azure Cosmos** database.
- Support file upload with processing (chunking for files > 5 MB) and indexing into Azure AI Search.
- Ensure the application is performant, secure, and scalable with async processing where possible.

## Business Requirements
- **User Authentication & Authorization:**  
  - Provide a secure login through Microsoft Entra in the frontend.
  - Use in-memory token storage (do not use session or local storage).
  - Enforce backend authorization with Microsoft Entra.
  
- **Chat Functionality:**  
  - **Multi-turn Chatbot:**  
    - Implement a multi-turn chat interface leveraging Azure Open AI models.
    - Store general conversation history in Azure Cosmos for persistent storage.
  
  - **Chatting Over Uploaded Files:**  
    - Enable users to ask follow-up questions or chat specifically about the content of uploaded files.
  
- **File Upload & Processing:**  
  - Allow users to upload one or more files (PDF and text formats).
  - Validate file formats and use chunking for files greater than 5 MB.
  - Upload files to Azure Blob Storage.
  - Process files to generate vector embeddings and index them into Azure AI Search for enhanced retrieval during file-based chats.

- **Integration & Deployment:**  
  - Dockerize frontend, backend, and database components.
  - Use Docker Compose for local orchestration.
  - Manage IaC with Bicep and azd scripts for Azure deployments.

## Non-functional Requirements
- **Performance & Scalability:**  
  - Utilize asynchronous processing to enhance responsiveness.
  - Ensure the system can scale as user load increases.
  
- **Security:**  
  - Implement robust authentication and authorization.
  - Maintain sensitive tokens in memory only.
  
- **Maintainability:**  
  - Organize backend services in a modular fashion, using clear naming conventions (prefix `rag_` is used for better readability).
  - Provide comprehensive logging and error handling.
  
- **Deployment & Monitoring:**  
  - Enable continuous integration and deployment (CI/CD) with GitHub Actions.
  - Monitor system health and performance with structured logging.