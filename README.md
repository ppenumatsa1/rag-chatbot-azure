# RAG Chatbot Azure

Welcome to the RAG Chatbot Azure project! This repository contains a full-stack implementation of a Retrieval-Augmented Generation (RAG) chatbot powered by Azure services. The solution is designed for secure, scalable, and intelligent document-based conversations, leveraging Microsoft Entra authentication, Azure OpenAI, Azure AI Search, and Azure Cosmos DB.

## Project Structure

- [`backend/`](./backend) — FastAPI backend with Azure integration
- [`frontend/`](./frontend) — React frontend with MSAL authentication
- [`docs/`](./docs) — Design documentation
- [`infra/`](./infra) — Infrastructure-as-Code (Bicep, azd)
- [`deploy/`](./deploy) — Deployment scripts

## Quick Start

1. **Clone the repository**
   ```sh
   git clone <repo-url>
   cd rag_chatbot_azure
   ```
2. **Setup environment variables**
   - Copy `.env.example` to `.env.local` in both `backend/` and `frontend/` and fill in required secrets.
3. **Prepare environment for Docker Compose**
   - Make sure Docker Desktop is running.
   - Open a terminal in the project root.
   - Run the setup script to generate the `.env` file:
     ```sh
     bash scripts/setup-env.sh docker
     ```
   - Then build and start all services:
     ```sh
     docker-compose -f docker-compose.dev.yml up --build
     ```
   - To stop the services, press `Ctrl+C` in the terminal, then run:
     ```sh
     docker-compose -f docker-compose.dev.yml down
     ```
4. **Access the app**
   - Frontend: [http://localhost:3000](http://localhost:3000)
   - Backend: [http://localhost:8000/docs](http://localhost:8000/docs)

## Documentation & Setup

- [Backend Setup & Usage](./backend/README.md)
- [Frontend Setup & Usage](./frontend/README.md)

For detailed design, see [`docs/design/`](./docs/design/).

---

## Backend

See [backend/README.md](./backend/README.md) for:

- Environment setup
- Running locally
- Azure integration
- API endpoints
- Authentication & authorization

## Frontend

See [frontend/README.md](./frontend/README.md) for:

- Environment setup
- Running locally
- MSAL authentication
- Model selection UI
- File upload & chat features

---

## Contributing

Pull requests and issues are welcome! Please see the [docs/design/](./docs/design/) folder for architecture and feature breakdowns.

## License

MIT License
