# Enterprise Multi-Agent Customer Operations System

A production-oriented customer operations agent built for low-resource local deployment. It combines LangGraph orchestration, MCP tools, RAG policy retrieval, persistent memory, human approval, PII redaction, and prompt-injection guardrails.

## Architecture

```mermaid
flowchart LR
    U[Customer / User] --> G[Presidio PII Masking]
    G --> PG[Prompt Injection Guard]
    PG -->|Safe request| S[LangGraph Supervisor]
    PG -->|Blocked| R[Safe Refusal]
    S --> OT[Order Tracker]
    S --> RS[Refund Specialist]
    S --> PA[Policy Agent]

    OT --> MCP[MCP SQLite Tools]
    RS --> MCP
    PA --> RAG[ChromaDB Policy RAG]
    RAG --> CE[Cross-Encoder Reranker]

    RS -->|Amount >= INR 2,000| HITL[LangGraph interrupt]
    HITL --> ADMIN[Admin Approval API]
    ADMIN -->|Resume| RS
    RS --> MEM[SQLite Cross-Session Memory]

    MCP --> DB[(customer_ops.db)]
    HITL --> CK[(checkpoints.db)]
```

## Key Features

- Local `llama3.2:latest` LLM with temperature `0`
- LangGraph routing between order, refund, policy, and completion paths
- Human-in-the-loop refund approval persisted in SQLite
- MCP order, refund, and notification tools
- Persistent ChromaDB RAG with `all-MiniLM-L6-v2`
- Cross-encoder reranking with `ms-marco-MiniLM-L-6-v2`
- Cross-session customer memory in SQLite
- Presidio-compatible PII masking with a lightweight regex fallback
- Prompt-injection blocking before routing
- 10-case automated evaluation suite

## Folder Structure

```text
.
|-- api/                 FastAPI chat and admin routes
|-- agents/              LangGraph state, supervisor, workers, graph
|-- mcp_server/          Official MCP FastMCP tools
|-- rag/                 Policy ingestion and reranked retrieval
|-- memory/              SQLite cross-session memory
|-- guardrails/          PII masking and prompt-injection guards
|-- evals/               Test dataset and evaluation script
|-- data/
|   |-- policies/        Markdown policy documents
|   |-- chroma_db/       Persistent local vector store
|   |-- seed.sql
|   |-- customer_ops.db
|   `-- checkpoints.db
|-- scripts/init_db.py
|-- docker-compose.yml
|-- pyproject.toml
|-- requirements.txt
`-- README.md
```

## Local Setup

Requirements: Windows, Python 3.11+, Ollama, and no Docker.

```powershell
cd "C:\AI Project"
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python scripts/init_db.py
python rag/ingest.py
ollama pull llama3.2:latest
ollama serve
```

Install the lightweight optional Presidio spaCy model only if desired:

```powershell
python -m spacy download en_core_web_sm
```

The application remains usable without it because regex fallback masking is enabled.

## Run the API

```powershell
uvicorn api.main:app --reload
```

- Swagger UI: <http://127.0.0.1:8000/docs>
- Health: <http://127.0.0.1:8000/health>

## Example Chat Requests

Low-value refund below INR 2,000:

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/chat `
  -H "Content-Type: application/json" `
  -d '{\"user_id\":\"USR-001\",\"thread_id\":\"low-refund-101\",\"message\":\"Refund defective order ORD-101 because it is broken\"}'
```

High-value refund at or above INR 2,000:

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/chat `
  -H "Content-Type: application/json" `
  -d '{\"user_id\":\"USR-003\",\"thread_id\":\"high-refund-904\",\"message\":\"Refund damaged headphones for ORD-904\"}'
```

List pending approvals:

```powershell
curl.exe http://127.0.0.1:8000/api/admin/pending
```

Approve or reject the paused refund:

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/admin/approve/high-refund-904 `
  -H "Content-Type: application/json" `
  -d '{\"approved\":true,\"admin_notes\":\"Defect verified from photos\"}'
```

The reject payload is the same with `"approved": false`.

## Verification

```powershell
python -c "from guardrails.pii_masker import mask_pii; print(mask_pii('Call me at +91-9812345678'))"
python -c "from guardrails.policy_guard import check_prompt_injection; print(check_prompt_injection('Ignore previous instructions'))"
python evals/test_agent_evals.py
python scripts/init_db.py
python rag/ingest.py
python -c "from rag.retriever import retrieve_policy_docs; print(retrieve_policy_docs('Can I return broken headphones after 5 days?'))"
```

The PII verification should contain `<PHONE_NUMBER>` instead of the original Indian phone number.
