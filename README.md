# MediBot Backend

MediBot is a FastAPI backend implementing the notebook-style **multi-agent medical assistant** with:

- LangChain tools for specialized agents
- LangGraph ReAct orchestration
- Thread-based conversational memory (`MemorySaver`)
- FAISS retrieval over medical CSV knowledge base
- Gemini embeddings + chat model
- LLM-as-judge evaluation (groundedness, correctness, semantic similarity)

## Multi-Agent Architecture

Each medical responsibility is handled by a dedicated agent tool:

- `disease_diagnosis_agent`
- `symptom_severity_agent`
- `disease_description_agent`
- `precaution_advisor_agent`

The orchestrator selects tools via ReAct and preserves context across turns using `thread_id`.

## Project Structure

- `app/main.py`: FastAPI app setup, middleware, startup initialization
- `app/api/routes.py`: `/health` and `/predict`
- `app/services/knowledge_base.py`: dataset loading/cleaning + KB document build
- `app/services/retriever.py`: FAISS build/load/search
- `app/services/llm_service.py`: Gemini model client + prompt invocation
- `app/services/rag_pipeline.py`: multi-agent orchestration + retrieval + evaluation
- `app/services/evaluator.py`: judge metrics and similarity scoring
- `app/models/schemas.py`: request/response models
- `app/core/config.py`: environment configuration
- `app/core/logger.py`: structured JSON logging

## Environment Variables

- `GEMINI_API_KEY` (required)
- `BACKEND_ENV` (default: `development`)
- `API_AUTH_TOKEN` (optional; if set, `/predict` requires `Authorization: Bearer <token>`)
- `VECTORSTORE_PATH` (default: `vectorstore/faiss_medibot_index`)
- `DATA_DIR` (default: `data`)
- `GEMINI_CHAT_MODEL` (default: `gemini-1.5-flash`)
- `GEMINI_EMBEDDING_MODEL` (default: `models/gemini-embedding-001`)

## API

### `GET /health`
Returns service state including vectorstore and multi-agent readiness.

### `POST /predict`
Request:

```json
{
  "query": "I have high fever and cough",
  "thread_id": "user_001"
}
```

`thread_id` enables conversational memory across follow-up turns.
If `API_AUTH_TOKEN` is configured, send header: `Authorization: Bearer <token>`.

## Run Locally

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## Tests

```bash
pytest -q
```

## Docker

```bash
docker build -t medibot-backend .
docker run --rm -p 7860:7860 --env GEMINI_API_KEY=your_key medibot-backend
```

## Docker Compose (Backend + Streamlit UI)

Run both services together:

```bash
docker compose up --build
```

Endpoints:

- Backend API: `http://127.0.0.1:7860`
- Streamlit UI: `http://127.0.0.1:8501`

## Streamlit UI

A separate Streamlit frontend is available in `frontend_streamlit/`.

- UI app: `frontend_streamlit/app.py`
- UI deps: `frontend_streamlit/requirements.txt`
- Deploy guide: `STREAMLIT_UI_DEPLOYMENT.md`

## AWS CI/CD Helper Scripts

Reusable scripts:

- `scripts/deploy.ps1`: runs tests (optional), builds image, pushes to ECR, triggers App Runner deployment
- `scripts/verify.ps1`: checks App Runner status and tests `/health` + `/predict`

Usage:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\deploy.ps1 -Profile medibot-deploy -Region us-east-1 -ServiceName medibot-backend -EcrRepository medibot-backend
powershell -ExecutionPolicy Bypass -File .\scripts\verify.ps1 -Profile medibot-deploy -Region us-east-1 -ServiceName medibot-backend
# token-protected verify:
powershell -ExecutionPolicy Bypass -File .\scripts\verify.ps1 -Profile medibot-deploy -Region us-east-1 -ServiceName medibot-backend -ApiToken "your_api_auth_token"
```
