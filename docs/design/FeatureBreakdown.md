# Feature Breakdown for Iterative MVP Design

## Business Features

1. **User Authentication & Authorization**
   - Frontend login integration with Microsoft Entra.
   - In-memory token storage to enhance security.
   - Backend authorization using Microsoft Entra.

2. **Chat Functionality**
   - **Multi-turn Chatbot:**  
     - Implement a conversational interface for general multi-turn dialogues using Azure Open AI models.
     - Persist general conversation history in Azure Cosmos.
   - **Chatting Over Uploaded Files:**  
     - Enable interactions specifically based on content extracted from files.
     - Allow users to reference file content and ask follow-up questions related to the uploaded documents.

3. **File Upload & Processing**
   - Provide a UI for uploading one or multiple files (PDF and text formats allowed).
   - Validate file format and enforce file size checks; implement chunking for files larger than 5 MB.
   - Upload files to Azure Blob Storage.
   - Process files to generate vector embeddings.
   - Index embeddings into Azure AI Search to facilitate file-based queries.

4. **Data Storage & Search Integration**
   - Store general chat history in Azure Cosmos.
   - Index file content into Azure AI Search to enable enhanced search and file-based conversation.

## Non-functional Features

1. **Performance & Scalability**
   - Use asynchronous processing in the backend to ensure responsiveness.
   - Design the system to handle increasing loads as user numbers grow.

2. **Security**
   - Integrate robust authentication using Microsoft Entra.
   - Maintain sensitive tokens in memory only.
   - Secure environment secrets using .env.local files and ensure they are not committed (using ignore files).

3. **Maintainability**
   - Employ a modular code structure with clear separations (routes, services, schemas, etc.).
   - Use consistent naming conventions (prefix `rag_` for backend modules).
   - Establish CI/CD practices with GitHub Actions to continuously integrate and deploy.

4. **Deployment & Containerization**
   - Dockerize all components (frontend, backend, database) using Docker Compose.
   - Securely manage environment variables (.env.local and .env.example files).
   - Use IaC (Bicep, azd) scripts to deploy Azure resources consistently.