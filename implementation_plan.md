# Saarthi AI - Implementation Plan

This document outlines the architecture, technology choices, and step-by-step implementation plan for **Saarthi AI**, the AI-Powered Multilingual Government Scheme Discovery & Application Assistant MVP.

## User Review Required

> [!IMPORTANT]
> This is a massive project with multiple moving parts (Frontend, Backend, Vector DB, RDBMS, AI Integrations). Building this entirely from scratch will be split into logical phases. Please review the proposed architecture and execution steps below before we begin coding.

## Open Questions

> [!WARNING]
> 1. **Sarvam AI & LLM API Keys**: Do you have the API keys for Sarvam AI and the preferred LLM (Gemini/OpenAI/Claude) available to inject into the `.env` file once we set up the backend?
> 2. **n8n Workflow Hosting**: For the n8n workflows, do you want a self-hosted n8n instance added to the `docker-compose.yml`, or are you using n8n cloud?
> 3. **Database Hosting**: Will we be using local docker containers for development (PostgreSQL, Redis, Qdrant) or do you have external URIs? I will set up a local `docker-compose.yml` for seamless development.

## Proposed Changes

We will split the repository into distinct areas.

### 1. Project Infrastructure

We will create the core DevOps and infrastructure setup to run the MVP locally.

#### [NEW] `docker-compose.yml`
Sets up:
- PostgreSQL (Transactional DB)
- Redis (Caching/Rate Limiting)
- Qdrant (Vector DB)

#### [NEW] `.github/workflows/ci.yml`
GitHub Actions pipeline for linting, testing, and building Docker images.

---

### 2. Backend (FastAPI + Python 3.12)

The backend will follow a strict clean architecture using Domain-Driven Design principles.

#### [NEW] `backend/requirements.txt`
Dependencies: `fastapi`, `uvicorn`, `sqlalchemy[asyncio]`, `alembic`, `asyncpg`, `pydantic`, `qdrant-client`, `redis`, `python-jose`, `passlib`.

#### [NEW] `backend/app/models/*.py`
SQLAlchemy Async models corresponding to:
- `users`
- `voice_sessions`
- `schemes`
- `scheme_chunks`
- `applications`
- `application_answers`
- `conversation_history`

#### [NEW] `backend/app/core/db.py` & `backend/alembic.ini`
Database connection pooling and migrations setup.

#### [NEW] `backend/app/services/ai/`
- `llm_provider.py`: Abstraction over Gemini/OpenAI.
- `sarvam_client.py`: STT, TTS, and Translation integrations.

#### [NEW] `backend/app/rag/`
- `retriever.py`: Hybrid search using Qdrant (Vector) + BM25/Payload filtering (Keyword).
- `ingestion.py`: Logic to chunk and embed scheme documents.

#### [NEW] `backend/app/api/v1/`
Endpoints implementations:
- `/stt`
- `/profile/extract`
- `/retrieval/search`
- `/eligibility/evaluate`
- `/application/form-step`
- `/application/generate`
- `/tts`

---

### 3. Frontend (Next.js 15 + React 19)

A mobile-first progressive web app built for accessibility.

#### [NEW] `frontend/package.json`
Dependencies: `next`, `react`, `react-dom`, `@tanstack/react-query`, `zustand`, `tailwindcss`, `shadcn-ui`.

#### [NEW] `frontend/src/app/page.tsx`
Main conversational interface.

#### [NEW] `frontend/src/store/chatStore.ts`
Zustand store for managing the conversational form state and audio interaction contexts.

#### [NEW] `frontend/src/components/voice/`
React components for STT input, audio visualizers, and playback.

---

### 4. n8n Workflows

#### [NEW] `n8n/workflows/scheme_discovery.json`
Exported n8n workflow for discovering schemes (Workflow 1).

#### [NEW] `n8n/workflows/application_assistant.json`
Exported n8n workflow for conversational form filling and PDF generation (Workflow 2).

---

## Verification Plan

### Automated Tests
- We will set up `pytest` for the FastAPI backend, covering the eligibility engine logic to ensure strict criteria evaluation without hallucinations.
- We will set up Jest for critical frontend React hooks and state management.

### Manual Verification
- Start the `docker-compose` environment.
- Run the FastAPI backend and interact via Swagger UI (`/docs`).
- Start the Next.js frontend and perform a simulated audio/text conversation to extract a profile and find a scheme.
- Verify the PDF output generation for the draft application.

Please click **Proceed** or provide your feedback to begin the implementation phase!