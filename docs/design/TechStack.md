# Technology Stack

## Frontend
- **Framework:** React (JavaScript only, no TypeScript)
- **UI Components:** Custom components along with CSS frameworks (e.g., Bootstrap or Material-UI)
- **Authentication:** Integration with Microsoft Entra
- **API Communication:** REST API using asynchronous calls

## Backend
- **Framework:** Python FastAPI
- **Services:** 
  - Chat Service (for multi-turn interactions with Azure Open AI models)
  - File Upload Service (handling file uploads and validations)
  - File Indexing Service (processing files to vector embeddings, indexing in Azure AI Search)
- **Database:** Azure Cosmos (for storing chat history and conversation data)
- **Storage:** Azure Blob Storage (for file uploads)
- **Async Processing:** Utilize Python async/await throughout services

## Azure Services
- **Azure OpenAI:** Used for generating conversational responses with models such as GPT 4o-mini & GPT-4o.
- **Azure Blob Storage:** For storing and retrieving uploaded files.
- **Azure Cosmos:** For persisting chat conversation data.
- **Azure Container Apps:** For hosting the containerized application components.
- **Azure Key Vault:** For securely storing secrets and credentials.
- **Azure Container Registry:** For storing Docker images.
- **Azure App Insights:** For monitoring application performance.
- **Azure Log Analytics:** For logging and analyzing application logs.

## Infrastructure & Deployment
- **Containerization:** Docker for all components (frontend, backend, database)
- **Orchestration:** Docker Compose for local development; Azure Container Apps for production
- **IaC:** Bicep and azd scripts for automated Azure deployments
- **CI/CD:** GitHub Actions for continuous integration and deployment
- **Monitoring:** Use Azure App Insights and Azure Log Analytics for monitoring and diagnostics

## Development & Ops
- **Logging & Monitoring:** Structured logging integrated within backend services
- **Version Control:** Git with feature branching for iterative implementation