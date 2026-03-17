# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Course Materials RAG System — a full-stack app that lets users query course materials via semantic search and Claude-powered responses. Uses ChromaDB for vector storage, Anthropic Claude for generation, and serves a web UI from a FastAPI backend.

## Build & Development

```bash
# Install dependencies
uv sync

# Run dev server (option A)
./run.sh

# Run dev server (option B)
cd backend && uv run uvicorn app:app --reload --port 8000
```

- **Web UI:** http://localhost:8000
- **API docs (Swagger):** http://localhost:8000/docs
- **Requires:** Python 3.13+, uv, `.env` file with `ANTHROPIC_API_KEY` in project root

### Quality Checks

```bash
./quality.sh          # Run all checks (formatting + tests)
./quality.sh format   # Auto-format code with black
./quality.sh check    # Check formatting without modifying files
./quality.sh test     # Run tests only
```

- **Formatter:** black (line-length 88, target Python 3.13)

## Development Rules

- **Always use `uv`** for dependency management and running Python. Use `uv sync` to install, `uv run` to execute. Never use `pip` or bare `python` directly.
- **Keep CLAUDE.md in sync:** Update this file whenever significant changes are made to the project (new endpoints, architecture changes, new patterns, config changes, etc.).
- **Format with black:** All Python code must pass `black --check`. Run `./quality.sh format` before committing.

## Architecture

### Query Flow

```
Frontend (POST /api/query) → FastAPI → RAGSystem.query()
  → SessionManager (get history)
  → AIGenerator (1st Claude call with tool definitions)
    → If Claude invokes tool: ToolManager → CourseSearchTool → VectorStore (ChromaDB)
    → 2nd Claude call with search results
  → SessionManager (store exchange)
  → Response {answer, sources, session_id} → Frontend renders markdown
```

### Key Design Decisions

- **Tool-based RAG, not automatic retrieval:** Claude decides whether to search via the `search_course_content` tool. This means a two-turn pattern: first call lets Claude decide, second call includes tool results.
- **Sentence-based chunking with overlap:** `document_processor.py` splits on sentence boundaries (800 chars, 100 overlap) rather than fixed-size windows.
- **Two ChromaDB collections:** `course_catalog` stores course metadata for semantic name resolution; `course_content` stores chunked material. Course name lookups use vector similarity against the catalog.
- **In-memory sessions:** `SessionManager` tracks conversation history per session (max 2 exchanges). Sessions are lost on restart.
- **Frontend served by backend:** FastAPI mounts `frontend/` as static files — no separate frontend server needed.

### Backend (`backend/`)

| File | Role |
|---|---|
| `app.py` | FastAPI app, endpoints (`/api/query`, `/api/courses`), startup doc loading |
| `rag_system.py` | Orchestrator — wires together all components |
| `ai_generator.py` | Claude API calls, system prompt, tool execution loop |
| `search_tools.py` | Tool interface, `CourseSearchTool`, `ToolManager` registry |
| `vector_store.py` | ChromaDB wrapper, semantic search, course name resolution |
| `document_processor.py` | Parses structured course docs, sentence-based chunking |
| `session_manager.py` | In-memory conversation history per session |
| `models.py` | Pydantic models: `Course`, `Lesson`, `CourseChunk` |
| `config.py` | Dataclass config loaded from `.env` |

### Frontend (`frontend/`)

Vanilla JS single-page app. `script.js` handles chat interaction, `marked.js` renders markdown responses, sources shown in collapsible `<details>` elements.

### Document Format

Files in `docs/` must follow this structure:
```
Course Title: [title]
Course Link: [url]
Course Instructor: [name]

Lesson 0: [title]
Lesson Link: [url]
[content...]
```

Documents auto-load from `../docs` on server startup. ChromaDB persists to `backend/chroma_db/` (gitignored).

### Config Defaults (`backend/config.py`)

- Model: `claude-sonnet-4-20250514` (temp=0, max_tokens=800)
- Embeddings: `all-MiniLM-L6-v2`
- Chunk: 800 chars / 100 overlap
- Search: top 5 results
- History: 2 exchanges retained
