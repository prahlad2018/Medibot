# MediBot: A RAG and evaluation prototype

MediBot is a portfolio project that turns a multi-agent notebook into a FastAPI service with a Streamlit demo. It explores how to retrieve supporting context, route a question to specialized tools, and return evaluation scores alongside a generated answer.

**Demo only.** This project is not clinically validated and is not intended for diagnosis or treatment. Use fictional examples, not patient or personal information.

## How it works

1. **Retrieve:** Gemini embeddings and FAISS retrieve relevant entries from the project's CSV knowledge base.
2. **Orchestrate:** LangGraph routes the query to specialized LangChain tools. An in-memory checkpointer groups follow-ups by `thread_id`.
3. **Evaluate:** The API returns an answer and, when available, retrieval, groundedness, correctness, and semantic similarity metrics.

### What the scores tell you

| Signal | What the implementation measures |
| --- | --- |
| Retrieval | Score and relevance label for the top FAISS match |
| Groundedness | An LLM judge rates the answer against the retrieved text |
| Correctness | An LLM judge rates the query and answer without an independent reference answer |
| Semantic similarity | Cosine similarity between the query and answer embeddings |

These are debugging signals, not validated accuracy metrics. A high similarity or judge score does not establish that an answer is correct. See the [evaluator implementation](app/services/evaluator.py) and [tests](tests/).

## Try it locally

**Docker Compose:** Create a local `.env` file in the repository root:

```dotenv
GEMINI_API_KEY=<your-api-key>
GEMINI_CHAT_MODEL=<supported-chat-model-id>
```

Choose a chat model available to your key from the [Gemini model list](https://ai.google.dev/gemini-api/docs/models). The repository's fallback chat model is a legacy identifier; set the override explicitly. Keep `.env` out of Git.

```bash
docker compose up --build
```

- Streamlit demo: <http://127.0.0.1:8501>
- Backend readiness fields: <http://127.0.0.1:7860/health> (check `vectorstore_loaded` and `multi_agent_ready`)
- Interactive API docs: <http://127.0.0.1:7860/docs> (open `POST /predict`, select **Try it out**, and use a fictional example with a unique `thread_id`)

**Python backend only:** From the repository root with Python 3.11, create and activate a virtual environment, then install and run the backend. It reads the same local `.env`.

```bash
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Without an explicit port, the Python backend listens at <http://127.0.0.1:8000/docs>.

### Backend settings and tests

- `GEMINI_API_KEY`: Gemini API credential. Keep it on the backend.
- `GEMINI_CHAT_MODEL`: Chat model ID; set it explicitly for the demo.
- `GEMINI_EMBEDDING_MODEL`: Embedding model ID. Keep it compatible with the saved FAISS index; changing it may require rebuilding the index.
- `API_AUTH_TOKEN`: Optional bearer token for `POST /predict`. If enabled, API clients must send `Authorization: Bearer <token>`. For Streamlit token setup, see the [UI guide](STREAMLIT_UI_DEPLOYMENT.md).
- `BACKEND_ENV`, `DATA_DIR`, and `VECTORSTORE_PATH`: Environment name and storage locations. Defaults are `development`, `data`, and `vectorstore/faiss_medibot_index`.

```bash
python -m pytest -q
```

## Explore the repo

- [Original notebook](MediBot.ipynb) and [FastAPI routes](app/api/routes.py)
- [Retrieval and orchestration pipeline](app/services/rag_pipeline.py)
- [Streamlit app](frontend_streamlit/app.py) and [UI setup guide](STREAMLIT_UI_DEPLOYMENT.md)
- [Deployment runbook](DEPLOYMENT_RUNBOOK.md), [production guide](PRODUCTION_GUIDE.md), and [AWS deployment and verification scripts](scripts/)
