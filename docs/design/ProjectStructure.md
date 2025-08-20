# Project Structure for rag_chatbot_azure

.
├── .github
│   └── workflows
│       └── ci-cd.yml
├── backend
│   ├── .env.local         # Local development secrets (should not be committed)
│   ├── .env.example       # Sample environment variable file
│   ├── .gitignore         # Files to be ignored in backend (including .env.local)
│   └── app
│       ├── core
│       │   ├── config
│       │   │   └── rag_config.py
│       │   ├── exceptions
│       │   │   └── rag_exceptions.py
│       │   ├── logs
│       │   │   └── rag_logs.py
│       │   ├── models
│       │   │   └── rag_models.py
│       │   ├── schemas
│       │   │   ├── rag_file_service_schema.py
│       │   │   ├── rag_search_service_schema.py
│       │   │   └── rag_chat_service_schema.py
│       │   └── __init__.py
│       ├── db
│       │   └── rag_db.py
│       ├── routes
│       │   ├── rag_file_routes.py
│       │   ├── rag_chat_routes.py
│       │   └── rag_search_routes.py
│       ├── services
│       │   ├── rag_file_upload_service.py
│       │   ├── rag_file_index_service.py
│       │   └── rag_chat_service.py
│       └── __init__.py
├── frontend
│   ├── .env.local         # Local development secrets (should not be committed)
│   ├── .env.example       # Sample environment variable file for frontend
│   ├── .gitignore         # Files to be ignored in frontend (including .env.local)
│   ├── public
│   │   └── index.html
│   └── src
│       ├── components
│       │   ├── AuthComponent.js
│       │   ├── ChatComponent.js
│       │   └── FileUploadComponent.js
│       └── services
│           ├── apiService.js
│           └── authService.js
├── infra
│   ├── bicep
│   │   └── main.bicep
│   └── azd
│       └── deploy.azd.yaml
├── scripts
│   └── db_init
│       └── init.sql
└── docs
    ├── design
    │   ├── PRD.md
    │   ├── UserFlow.md
    │   ├── TechStack.md
    │   ├── ProjectStructure.md
    │   └── FeatureBreakdown.md