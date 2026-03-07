# AI Project Build Prompt (Updated)

This repository now implements the notebook-aligned MediBot backend with:

- Multi-agent architecture (Diagnosis, Severity, Description, Precaution)
- LangChain tools (`@tool`)
- LangGraph ReAct orchestration (`create_react_agent`)
- Conversational memory via `MemorySaver` + API `thread_id`
- FAISS retrieval over merged medical CSV knowledge base
- Gemini chat + embedding models
- LLM-based evaluation metrics

## Current Production Modules

- `app/services/knowledge_base.py`: data loading, cleaning, KB document and severity-map preparation
- `app/services/retriever.py`: FAISS index build/load/search
- `app/services/llm_service.py`: Gemini client and prompt execution
- `app/services/rag_pipeline.py`: ReAct multi-agent orchestration + memory + evaluation pipeline
- `app/services/evaluator.py`: retrieval/groundedness/correctness/semantic metrics

## API Behavior

- `GET /health`: includes `vectorstore_loaded` and `multi_agent_ready`
- `POST /predict`: accepts `query` and optional `thread_id`, returns response + metrics

## Build/Run

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
pytest -q
```

## Deployment

Docker entrypoint remains:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 7860
```
