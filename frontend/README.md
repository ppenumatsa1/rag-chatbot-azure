# Frontend - RAG Chatbot Azure

This directory contains the React frontend for the RAG Chatbot Azure project. It provides a secure, modern UI for chat, document upload, and model selection, with Microsoft Entra authentication.

## Setup Instructions

1. **Environment Variables**
   - Copy `.env.example` to `.env.local` and fill in required Azure and API endpoints.
2. **Install Dependencies**
   ```sh
   npm install
   ```
3. **Run Locally**
   ```sh
   npm start
   ```
   Or use Docker:
   ```sh
   docker build -t rag-frontend .
   docker run -p 3000:3000 --env-file .env.local rag-frontend
   ```
4. **Access the App**
   - Visit [http://localhost:3000](http://localhost:3000)

## Features

- Microsoft Entra login (MSAL.js)
- In-memory token storage for security
- Chat UI (multi-turn, file-based)
- File upload with progress
- Model selection dropdown
- Modular components & hooks

## Development

- All code in `src/` folder
- Main entry: `src/App.js`
- Auth config: `src/config/msalConfig.js`
- API service: `src/services/apiService.js`

## Contributing

See root [README.md](../README.md) for project overview and contribution guidelines.
