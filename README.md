# Enterprise Multi-Agent Customer Ops System

Sprint 1 provides the local foundation for an enterprise customer operations system:

- Native SQLite for users, orders, and refund tickets.
- Official Python MCP SDK tools for order lookup, refund initiation, and notification simulation.
- Ollama for local LLM serving with `qwen2.5:3b`.
- Hugging Face embeddings and a cross-encoder reranker for the planned RAG layer.
- LangGraph checkpoint storage with SQLite.
- Local ChromaDB storage under `data/chroma_db/`.

## Folder Structure

```text
.
|-- api/
|-- agents/
|-- mcp_server/
|-- rag/
|-- memory/
|-- guardrails/
|-- evals/
|-- data/
|   |-- seed.sql
|   `-- customer_ops.db
|-- scripts/
|   `-- init_db.py
|-- pyproject.toml
|-- requirements.txt
|-- .env.example
|-- .gitignore
|-- docker-compose.yml
`-- README.md
```

## Sprint 1 Setup

Use Python 3.11 or newer and Ollama installed locally.

```powershell
cd "C:\AI Project"
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python scripts/init_db.py
ollama pull qwen2.5:3b
```

If Ollama is already running:

```powershell
ollama serve
```

## Verify the Database

```powershell
python -c "import sqlite3; c=sqlite3.connect('data/customer_ops.db'); print(c.execute('SELECT order_id, amount_inr, status FROM orders ORDER BY order_id').fetchall())"
```

Expected low-value orders:

- `ORD-101`, INR 899
- `ORD-102`, INR 1499

Expected high-value orders:

- `ORD-904`, INR 4500
- `ORD-905`, INR 12999

## Run the MCP Server

```powershell
python mcp_server/server.py
```

The server exposes:

- `get_order_status(order_id)`
- `initiate_refund(order_id, amount_inr, reason)`
- `send_notification(user_email, subject, message)`

The notification tool only logs and simulates delivery; it does not send real email.

## Architecture Notes

`customer_ops.db` stores operational data. `checkpoints.db` is reserved for LangGraph `SqliteSaver` state. `data/chroma_db/` will hold local RAG vectors. Deployment settings in `docker-compose.yml` are a reference only; Sprint 1 is designed to run natively on Windows without Docker.

## Sprint 2 RAG and Memory Verification

After installing dependencies:

```powershell
python rag/ingest.py
python -c "from rag.retriever import retrieve_policy_docs; print(retrieve_policy_docs('Can I return broken headphones after 5 days?'))"
python -c "from memory.mem0_manager import save_user_memory, get_user_memory; print(save_user_memory('USR-001', 'The customer prefers email and has a broken headphones issue')); print(get_user_memory('USR-001'))"
```
