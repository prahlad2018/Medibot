# MediBot Production Guide

## 1. Architecture

MediBot now follows the same notebook-aligned architecture:

1. FastAPI route receives user query.
2. `RAGPipelineService` runs LangGraph ReAct orchestrator.
3. Orchestrator calls one or more specialized agent tools:
   - Diagnosis Agent
   - Severity Agent
   - Description Agent
   - Precaution Agent
4. `MemorySaver` keeps multi-turn state by `thread_id`.
5. Retrieval and evaluation metrics are returned with response.

## 2. Notebook-to-Production Mapping

- Notebook global cells -> modular services in `app/services`.
- Notebook tool functions -> LangChain `@tool` agents inside orchestrator.
- Notebook ReAct flow -> LangGraph `create_react_agent`.
- Notebook memory behavior -> `MemorySaver` + API `thread_id`.
- Notebook evaluation -> `EvaluatorService` metrics.

## 3. Specialized Agents

- `disease_diagnosis_agent(user_input)`:
  - Retrieves top disease context from FAISS.
  - Applies vague-query and low-confidence fallback gates.
- `symptom_severity_agent(disease_name)`:
  - Uses average severity score computed from datasets.
  - Returns Low/Medium/High categorical severity.
- `disease_description_agent(disease_name)`:
  - Extracts disease description from knowledge document.
- `precaution_advisor_agent(disease_name)`:
  - Extracts precautions from knowledge document.

## 4. ReAct Orchestration and Memory

- ReAct loop: Think -> Tool Action -> Observation -> Final response.
- The system prompt enforces tool usage behavior for symptom input and follow-ups.
- `thread_id` is passed through `/predict`; the same ID preserves conversation state.

## 5. Startup and Vector DB Loading

At startup:

1. Try loading FAISS index from `VECTORSTORE_PATH`.
2. If missing, load CSVs and build the index.
3. Build disease severity averages when datasets are available.
4. Initialize multi-agent orchestrator.

If anything fails, app stays alive and exposes startup error in `/health`.

## 6. API Contract

### `GET /health`

Includes:

- `vectorstore_loaded`
- `multi_agent_ready`
- optional startup error details

### `POST /predict`

```json
{
  "query": "I have chest pain and shortness of breath",
  "thread_id": "session_123"
}
```

Response includes:

- `answer`
- `retrieved_disease`
- `context`
- `metrics`
- `thread_id`

## 7. Environment Configuration

Required/important env vars:

- `GEMINI_API_KEY`
- `BACKEND_ENV`
- `VECTORSTORE_PATH`
- `DATA_DIR`
- `GEMINI_CHAT_MODEL`
- `GEMINI_EMBEDDING_MODEL`

## 8. Deployment (Hugging Face Spaces Docker)

1. Ensure datasets in `data/` or prebuilt FAISS in `vectorstore/`.
2. Add Space secret `GEMINI_API_KEY`.
3. Push repository with `Dockerfile`.
4. Space starts with:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 7860
```

5. Validate `/health`, then test `/predict` with a fixed `thread_id` across turns.

## 9. Common Issues

1. `vectorstore_loaded=false`:
   - missing API key, missing data files, or missing index files.
2. `multi_agent_ready=false`:
   - orchestrator failed to initialize (dependency/config issue).
3. Poor follow-up continuity:
   - changing `thread_id` between turns.

## 10. Recommended Next Improvements

1. Persist memory to durable storage (Redis/Postgres checkpointer) for multi-instance deployments.
2. Add explicit refusal flow for medication/prescription requests.
3. Add integration tests for multi-turn conversation trajectories.
4. Move from `on_event("startup")` to FastAPI lifespan handlers.

## 11. Streamlit Frontend Deployment

A separate Streamlit UI is available under `frontend_streamlit/` and is intended to be deployed independently from backend.

- Frontend deploy guide: `STREAMLIT_UI_DEPLOYMENT.md`
- Frontend uses only `MEDIBOT_BACKEND_URL`
- No Gemini API key is required in frontend
