# OpenRAG MCP Platform

A private, local-first **document Q&A platform**. Upload your own files, ask questions in plain language, and get answers that are **grounded in your documents, with sources**. Everything runs on your own machine: the language model, the vector database and the user accounts. No document is sent to a cloud AI service.

It also exposes the same search as an **MCP server**, so AI assistants that support the Model Context Protocol can use your documents as a tool.

| Sign in | Ask your documents |
|---|---|
| ![Login page](docs/screenshot-login.png) | ![Dashboard](docs/screenshot-dashboard.png) |

*Screenshots use test data only.*

## Features

- **Grounded answers with sources.** Every answer cites the document and chunk it came from. If nothing in your documents is close enough, it says so instead of guessing.
- **Local AI.** Answers come from a local model through [Ollama](https://ollama.com) (`llama3.2:3b`), and documents are embedded with `nomic-embed-text`.
- **Accounts and privacy.** Register and log in with JWT tokens and argon2 password hashing. Each user only ever sees, searches and deletes their own documents. This is covered by automated tests.
- **MCP server.** Tools `list_documents`, `search_documents` and `answer_question` for MCP-compatible assistants.
- **Modern web interface.** React 19, TypeScript and Tailwind CSS v4 with a "liquid glass" design.
- **Tested.** 24 automated tests (`pytest`), including tests that one user cannot read another user's documents.

## How it works

```
Browser (React) --> FastAPI --> PostgreSQL   (users, document records)
                       |------> ChromaDB     (vector search over chunks)
                       '------> Ollama       (embeddings and answers)

AI assistant --> MCP server --> FastAPI (same API, same permissions)
```

1. An uploaded `.txt`, `.md` or `.pdf` is split into overlapping chunks.
2. Each chunk is embedded and stored in ChromaDB.
3. A question is embedded, the closest chunks from **your** documents are retrieved, and the model answers using only those chunks.

## Tech stack

Python, FastAPI, SQLAlchemy (async), PostgreSQL 16, ChromaDB, Ollama, MCP Python SDK, React, TypeScript, Vite, Tailwind CSS, Docker Compose, pytest.

## Run it locally (Windows, PowerShell)

Requirements: Python 3.12+, Node 20.19+ or 22.12+, Docker Desktop, [Ollama](https://ollama.com).

```powershell
git clone https://github.com/Luffy23g/openrag-mcp-platform.git
cd openrag-mcp-platform

# Python environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Models
ollama pull llama3.2:3b
ollama pull nomic-embed-text

# Settings: copy the template, then fill in the 3 values (never commit .env)
Copy-Item .env.example .env

# Database
cd backend
docker compose up -d

# API (leave running)
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
cd frontend-react
npm install
npm run dev
```

Open <http://127.0.0.1:5173>, register an account, upload a document and ask a question.

In `.env`, set a database password made of letters and digits only, and a long random `OPENRAG_SECRET_KEY` (at least 32 characters).

## Run the tests

```powershell
cd backend
python -m pytest tests -q
```

The tests use a temporary SQLite database and a fake model, so they need no Docker and no Ollama.

## MCP server

Run from the `backend` folder:

```powershell
python -m app.mcp_server.server
```

It logs in to the API with `OPENRAG_MCP_USERNAME` and `OPENRAG_MCP_PASSWORD` and offers three tools: `list_documents`, `search_documents` and `answer_question`. Use a dedicated account for it, not your personal one.

## Security notes

- The API listens on `127.0.0.1` only. Do not expose it to the internet as is.
- Open registration is on by default for local use. Turn it off (`allow_registration`) before any deployment.
- `.env`, uploaded files and the `data/` folder are git-ignored. Never commit secrets or private documents.

## Roadmap

- [x] Core API, Ollama, retrieval-augmented answers with sources
- [x] Accounts, PostgreSQL, per-user document privacy
- [x] MCP server
- [x] React interface
- [x] Automated tests
- [ ] Docker deployment on a server with HTTPS
- [ ] Database migrations (Alembic) and login rate limiting
