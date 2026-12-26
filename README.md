# Twiggy Genie — AI Engineer Build

Order food from any MCP-capable AI assistant (Claude, Cursor, MCP Inspector) or from Twiggy's own chat UI.

## Stack
- **Backend**: Python 3.13, FastAPI, SQLAlchemy, SQLite
- **MCP**: `mcp` Python SDK v1, Streamable HTTP at `/mcp`
- **Frontend**: React 18 + TypeScript + Vite
- **LLM**: Groq `openai/gpt-oss-20b` via OpenAI-compatible client

## Setup

### Backend
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m app.seed
uvicorn app.main:app --reload --port 8000