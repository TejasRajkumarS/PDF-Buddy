<p align="center">
  <img src="assets/banner.png" alt="PDF Buddy, Your documents. Your AI. Your answers, backed by sources." width="100%">
</p>

<p align="center">
  <strong>Your documents. Your AI. Your answers, backed by sources.</strong><br>
  A local-first, single-user RAG assistant for asking questions across your own documents, with answers grounded in retrieved passages and citations that open the source page.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-0.1.0-FB923C?style=for-the-badge" alt="Version 0.1.0">
  <img src="https://img.shields.io/badge/local--first-yes-FB923C?style=for-the-badge" alt="Local first">
  <img src="https://img.shields.io/badge/Python-3.12%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12+">
  <img src="https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=black" alt="React 19">
  <img src="https://img.shields.io/badge/FastAPI-backend-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/LanceDB-vector%20%2B%20FTS-FB923C?style=for-the-badge" alt="LanceDB">
</p>

---

## The idea

Your files already contain the answers. Finding them shouldn't mean opening documents one by one or uploading private files to a generic chatbot.

**PDF Buddy turns your personal document library into a searchable knowledge base.** Upload documents, let the app index them locally, and ask questions in natural language. It retrieves relevant passages, generates an answer using those passages, and attaches inline citations such as `[1]` so you can verify the source in the integrated PDF viewer.

The guiding rule is simple: **when the documents do not contain enough evidence, PDF Buddy says so instead of making something up.**

## At a glance

- **Local-first library:** original files, conversations, metadata, and the search index are stored on the machine running PDF Buddy.
- **Grounded AI chat:** streaming answers with inline source citations and a fixed no-evidence response when retrieval finds no relevant passages.
- **Hybrid retrieval:** vector search and full-text search, fused with Reciprocal Rank Fusion (RRF), with optional local reranking.
- **Page-level source navigation:** select a citation to open the source in the in-app PDF viewer at the cited page.
- **Bring your own key:** configure Gemini, OpenAI, OpenRouter, or NVIDIA NIM in Settings.
- **Useful document coverage:** PDF (including OCR for scanned pages), DOCX, XLSX, TXT, and Markdown.
- **Single-user by design:** local mode needs no login; password mode is available for a protected self-hosted deployment.

## Screenshots

> **Screenshot slots:** These are intentionally marked placeholders, not captures of the running application. Replace each SVG with a real screenshot before presenting the repository as a production demo. Keep API keys, personal documents, and sensitive chat content out of screenshots.

<table>
  <tr>
    <td width="50%" align="center">
      <img src="assets/screenshots/chat-viewer,svg.png" alt="Chat screenshot placeholder" width="100%"><br>
      <strong>Chat</strong><br>
      <sub>Grounded responses, citations, and source chips.</sub>
    </td>
    <td width="50%" align="center">
      <img src="assets/screenshots/library-viewer.svg.png" alt="Library screenshot placeholder" width="100%"><br>
      <strong>Document library</strong><br>
      <sub>Collections, supported files, and indexing progress.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="assets/screenshots/pdf-viewer.svg" alt="PDF viewer screenshot placeholder" width="100%"><br>
      <strong>Cited PDF viewer</strong><br>
      <sub>Jump from an answer to its cited source page.</sub>
    </td>
    <td width="50%" align="center">
      <img src="assets/screenshots/setting-viewer.svg.png" alt="Settings screenshot placeholder" width="100%"><br>
      <strong>Settings</strong><br>
      <sub>Provider, models, chunking, sources, and reranking.</sub>
    </td>
  </tr>
</table>

### Replacing a placeholder

Save a real screenshot in `assets/screenshots/` and update the corresponding image path in this section. For example, change `chat.svg` to `chat.png`. The existing placeholder files are 16:9 SVGs sized at 1280 × 720 and can be replaced without changing the table layout.

## How it works

```mermaid
flowchart TD
    A[Upload documents] --> B[Validate file]
    B --> C[Extract text per page or sheet]
    C --> D{Scanned PDF page?}
    D -- Yes --> E[OCR with Tesseract at 200 DPI]
    D -- No --> F[Chunk extracted text]
    E --> F
    F --> G[Generate embeddings]
    G --> H[(LanceDB vector and full-text indexes)]

    Q[User question] --> R[Embed question]
    R --> S[Hybrid retrieval]
    H --> S
    S --> T[Reciprocal Rank Fusion]
    T --> U[Optional FlashRank reranking]
    U --> V{Relevant passages found?}
    V -- No --> W[Return fixed no-evidence response]
    V -- Yes --> X[Send question and passages to chat model]
    X --> Y[Stream answer with citations]
    Y --> Z[Open cited source page in PDF viewer]
```

### Ingestion

1. A user uploads a file through drag-and-drop or the file picker.
2. The backend validates the extension, content, size, duplicate hash, and collection.
3. A background worker extracts text per page or sheet. Scanned PDF pages with little embedded text are OCR-processed using Tesseract at 200 DPI.
4. Extracted text is split into overlapping token-based chunks.
5. The selected embedding model creates vectors, which are stored alongside the full-text index in LanceDB.

### Question answering

1. The user asks a question and chooses a scope: all documents, one collection, or selected documents.
2. PDF Buddy embeds the question and runs vector and full-text retrieval.
3. Reciprocal Rank Fusion combines the result lists. A relevance gate filters weak vector-only matches; full-text matches bypass that vector gate.
4. FlashRank can rerank the candidate passages locally when enabled.
5. The best passages are sent to the selected chat model. The answer streams to the browser using Server-Sent Events (SSE), with source information and inline citations.
6. Selecting a citation opens the original source in the in-app viewer at the cited page.

If retrieval finds no matching passages, PDF Buddy returns a fixed "couldn't find that in your documents" response without making a chat-model call.

## Features

### Chat

- Server-Sent Events streaming with `sources`, `delta`, `done`, and `error` events.
- Stop control for an in-progress response.
- Markdown responses with inline `[n]` citations.
- Strict grounding instructions: answer from retrieved evidence, do not invent facts or page references, acknowledge missing evidence, and surface conflicts between sources.
- Last 8 messages included as conversation context for follow-up questions.
- Automatically generated conversation titles based on the first question.
- Per-conversation scope: all documents, a collection, or up to 200 selected documents.
- Prompt and completion token usage recorded per answer.

### Library and collections

- Drag-and-drop or browse to upload documents.
- Indexing states and progress: `queued`, `processing`, `ready`, and `failed`, including failure reasons.
- Reprocess or delete documents after confirmation.
- Preview and download original files.
- Organize documents into uniquely named collections.
- Duplicate-content detection using SHA-256.

### Supported file types

| Type | Extraction behavior |
|---|---|
| PDF | Per-page text extraction; OCR for scanned pages with little embedded text |
| DOCX | Paragraphs and tables |
| XLSX | Each worksheet is treated as a page for indexing and source references |
| TXT | Plain text |
| Markdown | Markdown text |

### Retrieval defaults

| Setting | Default |
|---|---:|
| Chunk size | 700 tokens |
| Chunk overlap | 105 tokens |
| Sources per answer | 6 |
| Reciprocal Rank Fusion constant | 60 |
| Reranking | Enabled |
| Candidate pool | At least 25 and at least 5× the requested source count |

Chunking changes affect new uploads. To apply a changed embedding model or dimension to existing documents, reprocess those documents from the Library. A dimension change recreates the chunk index.

### AI providers

PDF Buddy uses LiteLLM for chat and embedding calls. Choose a provider and save one provider key in Settings. The presets below populate the matching chat and embedding model fields; these values remain editable.

| Provider | Preset chat model | Preset embedding model | Dimension |
|---|---|---|---:|
| Gemini | `gemini/gemini-3.5-flash-lite` | `gemini/gemini-embedding-001` | 1536 |
| OpenAI | `openai/gpt-4o-mini` | `openai/text-embedding-3-small` | 1536 |
| OpenRouter | `openrouter/openai/gpt-4o-mini` | `openrouter/openai/text-embedding-3-small` | 1536 |
| NVIDIA NIM | `nvidia_nim/meta/llama-3.1-8b-instruct` | `nvidia_nim/snowflake/arctic-embed-l` | 1024 |

Other LiteLLM-style provider/model IDs can be entered manually when compatible with the provider integration. The key must belong to the selected provider, and one saved key is used for both chat and embeddings. Provider-specific embedding arguments are handled by the application (for example, Gemini receives its task type; NVIDIA NIM receives neither `task_type` nor `dimensions`).

**Changing embedding configuration:** changing the embedding model or vector dimension requires re-indexing. Reprocess the existing documents after updating the configuration to ensure that stored vectors match the new model and dimension.

## Architecture

```text
Browser
└── React SPA (:5173 in development)
    └── Vite proxies /api
        │
        ▼
FastAPI application (:8000)
├── Routers
│   ├── auth
│   ├── settings
│   ├── health / stats
│   ├── collections
│   ├── documents
│   └── conversations (SSE streaming)
├── Ingestion
│   └── extract → chunk → embed → background queue
├── Retrieval
│   └── LanceDB vector + FTS → RRF → FlashRank reranking
├── LLM
│   └── LiteLLM chat streaming with the user-saved key
└── Storage
    ├── SQLite (metadata, chats, settings, usage)
    ├── uploads/ (original files)
    └── LanceDB (vectors and full-text index)
```

On startup, the API validates authentication configuration, runs Alembic migrations, starts the ingestion worker, and requeues documents left in `queued` or `processing` state by a previous run.

### Technology stack

| Layer | Technology |
|---|---|
| Frontend | React 19, TypeScript, Vite 8 |
| Styling | Tailwind CSS v4 |
| Routing and data | React Router 7, TanStack Query |
| UI motion and icons | Framer Motion, Lucide |
| PDF viewer | PDF.js |
| Markdown rendering | react-markdown |
| Backend | Python 3.12+, FastAPI, Uvicorn |
| ORM and migrations | SQLAlchemy 2, Alembic |
| Validation | Pydantic v2 |
| AI integration | LiteLLM |
| Vector and full-text search | LanceDB |
| Reranking | FlashRank |
| PDF extraction | PyMuPDF |
| OCR | Tesseract via pytesseract and Pillow |
| Office documents | python-docx, openpyxl |
| Tokenization | tiktoken |
| Metadata database | SQLite (WAL mode) |

## Getting started

### Prerequisites

- Python 3.12 or newer.
- Node.js and npm compatible with the frontend dependencies.
- Tesseract OCR installed and available to the backend for scanned-PDF OCR.
- An API key for one of the supported providers (Gemini, OpenAI, OpenRouter, or NVIDIA NIM).

### 1. Clone the repository

Replace the URL with your GitHub repository URL.

```bash
git clone https://github.com/<your-username>/<your-repository>.git
cd <your-repository>
```

### 2. Install backend dependencies

Create and activate a virtual environment in the backend directory, then install the project from its `pyproject.toml` in editable mode with the dev extras (pytest and ruff):

```bash
cd backend
python -m venv .venv
```

**Windows PowerShell**

```powershell
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
Copy-Item .env.example .env
```

**macOS / Linux**

```bash
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

`.env` holds server settings only (auth, data directory, first-run model defaults). No API key goes in `.env`: add your own provider key in Settings after starting the app (step 6). Database migrations run automatically when the API starts.

Return to the repository root after installation:

```bash
cd ..
```

### 3. Install frontend dependencies

```bash
cd frontend
npm install
cd ..
```

### 4. Start the backend

From the repository root, with the backend virtual environment activated:

```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

The API listens on `http://localhost:8000`.

### 5. Start the frontend

In a second terminal:

```bash
cd frontend
npm run dev
```

Open `http://localhost:5173` in your browser. In development, Vite proxies `/api` requests to the FastAPI backend.

### 6. Configure your provider

1. Open **Settings** in PDF Buddy.
2. Select a provider.
3. Enter the provider's API key.
4. Confirm or edit the chat model, embedding model, and embedding dimension.
5. Save the settings.
6. Upload documents in **Library** and wait for indexing to complete.
7. Open **Chat**, ask a question, and select a citation to inspect its source.

## Docker deployment

The Docker image builds the frontend, installs Tesseract, prepares the tokenizer and reranker caches, and serves the frontend and API from one application process on port `8000`.

The application is designed to run as **one instance**. SQLite and the ingestion worker are not configured for horizontal scaling.

Example commands, assuming the Dockerfile is in the repository root:

```bash
docker build -t pdf-buddy .
docker volume create pdfbuddy-data

docker run -d \
  --name pdf-buddy \
  -p 8000:8000 \
  -v pdfbuddy-data:/data \
  -e APP_PASSWORD="replace-with-a-long-password" \
  -e SESSION_SECRET="replace-with-a-long-random-secret" \
  pdf-buddy
```

For password-protected deployment:

- `APP_PASSWORD` must be at least 12 characters.
- `SESSION_SECRET` must be configured.
- Put the application behind HTTPS before exposing it beyond a trusted local environment.
- Keep the `/data` volume persistent so the database, uploads, and index survive container replacement.
- Use a strong password and a randomly generated session secret. Do not commit secrets to Git.

The example enables password mode. Local development mode does not require login. The AI provider key is configured in the application's Settings and stored in the server-side database; it is deliberately not supplied through `backend/.env` or an environment-variable fallback.

## Data, privacy, and security

### What stays local

The following are stored on the machine or server running PDF Buddy:

- Original uploaded documents.
- SQLite application database, including collections, document metadata, conversations, messages, settings, and usage records.
- LanceDB vector and full-text index.
- User-saved provider key, stored server-side.

In local development, application data is stored under `backend/data/`. In Docker, persist the `/data` volume.

### What is sent to the selected AI provider

Using a hosted provider involves external data transfer. PDF Buddy sends:

- Extracted document chunks when generating embeddings.
- The user's question and retrieved passages when generating an answer.

The original document files, local SQLite database, and complete vector index are not uploaded as a single library export by this workflow. Review your provider's data-handling terms before sending confidential or regulated information.

### Application protections

- Provider keys are stored only in the server-side application database and are never returned to the browser; the API reports only `api_key_set`.
- No provider key is stored in `backend/.env`, and there is no environment-variable fallback for provider keys.
- Protected API routes are used in password mode.
- Password sessions use a 30-day HttpOnly, SameSite=Lax cookie.
- Five wrong passwords lock an address for 15 minutes.
- Changing the password revokes existing sessions.
- Upload validation and standard security headers are enabled, including content security, frame, and referrer protections.

Local-first storage is not a substitute for securing the host, its backups, or its network exposure.

## Limits and current design decisions

| Area | Current behavior |
|---|---|
| Users | Single user |
| Authentication | No login in local mode; one shared password in password mode |
| Provider credentials | One saved provider key, used for chat and embeddings |
| Default upload limit | 100 MB (configurable) |
| PDF extraction cap | 2,000 pages |
| Extracted-text cap | 10 million characters |
| Conversation scope | All documents, one collection, or up to 200 selected documents |
| Follow-up context | Last 8 messages |
| Deployment | Single application instance |
| Database | SQLite with WAL mode |
| Horizontal scaling | Not supported by the current worker and SQLite design |

Additional considerations:

- Changing chunk size or overlap affects new uploads; reprocess documents as needed to apply new indexing behavior.
- Changing the embedding model or dimension requires reprocessing existing documents.
- The same provider key must be valid for both configured chat and embedding models.
- Password mode is a shared password, not per-user account management.
- A light theme is tokenized in the design system but is not yet available as a user-selectable theme.

## Testing and quality checks

Latest reported project verification:

| Check | Recorded result |
|---|---|
| Backend tests | 92 passing |
| Ruff | Clean |
| Frontend lint | Passing |
| Production frontend build | Passing |
| Copy check | Passing |
| Playwright E2E flows | Verified |

These are the latest recorded results from the project description; rerun the checks against the current checkout before treating them as a release gate. Run the copy check with:

```powershell
backend/.venv/Scripts/python.exe scripts/check_copy.py
```

## Project status

**PDF Buddy v0.1.0, all planned phases (0-5) are complete.**

- [x] Phase 0, application shell
- [x] Phase 1, document ingestion and indexing
- [x] Phase 2, streaming chat
- [x] Phase 3, scoping, reranking, and PDF viewer
- [x] Phase 4, tests and hardening
- [x] Phase 5, Docker and password-protected deployment

## Design system

PDF Buddy uses a warm, dark interface intended for focused reading and research.

| Token | Value |
|---|---|
| Background | `#070504` |
| Primary accent | `#FB923C` |
| Font | Inter for UI and headings, JetBrains Mono for model IDs and file metadata (all self-hosted) |

Panels are flat and solid with hairline borders. Elevation comes from borders, not blur or shadows.

## Contributing

This project is currently described as a single-user application. If you plan to accept contributions, consider adding contribution guidelines, an issue template, and a development setup guide that match the repository's actual scripts and conventions.

## License

**No license has been specified yet.** Until a license is added to the repository, do not assume that the source is available for unrestricted reuse, redistribution, or modification.

---

<p align="center">
  <strong>Your documents hold the answers.</strong><br>
  PDF Buddy helps you find them, with evidence.
</p>
# PDF-Buddy
