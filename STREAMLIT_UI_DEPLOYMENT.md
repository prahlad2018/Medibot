# Streamlit UI Deployment Guide

This guide explains how to run and deploy the Streamlit chatbot UI that connects to your MediBot backend.

## 1. UI Location

- UI code folder: `frontend_streamlit/`
- Main UI app file: `frontend_streamlit/app.py`
- UI dependencies: `frontend_streamlit/requirements.txt`

## 2. How It Works

- UI sends `POST /predict` requests to backend.
- Backend URL is configurable with `MEDIBOT_BACKEND_URL`.
- Optional token auth is supported via `MEDIBOT_API_TOKEN`.
- Chat history is stored in Streamlit session state.
- Conversation memory is preserved using `thread_id` passed to backend.
- Loading spinner is shown while waiting for response.
- API/network errors are shown in UI with clear messages.
- No API key is used in frontend.

## 3. Run UI Locally

Run these commands from repo root:

```powershell
cd C:\Users\ishit\Devlopment\Medibot
python -m venv .venv-ui
.\.venv-ui\Scripts\Activate.ps1
pip install -r frontend_streamlit\requirements.txt
```

Set backend URL (optional if using local backend on `http://127.0.0.1:8000`):

```powershell
$env:MEDIBOT_BACKEND_URL="http://127.0.0.1:8000"
$env:MEDIBOT_API_TOKEN="your_api_auth_token"
```

Start UI:

```powershell
streamlit run frontend_streamlit\app.py
```

## 4. Deploy UI on Hugging Face Spaces

Deploy frontend and backend in separate Spaces (recommended).

### Backend Space

- Deploy current FastAPI backend separately (Docker Space).
- Keep backend private key/secrets only in backend Space.

### Frontend Space

1. Create new Space.
2. Choose SDK: `Streamlit`.
3. Push UI files from `frontend_streamlit/` to the root of that Space repo:
   - `app.py`
   - `requirements.txt`
4. In Space settings, add Variable:
   - `MEDIBOT_BACKEND_URL=https://<your-backend-space>.hf.space`
   - optional: `MEDIBOT_API_TOKEN=<your_api_auth_token>`
5. Deploy and test chat flow.

## 5. Deploy UI via Git (separate repo)

1. Create new git repo for UI.
2. Copy content of `frontend_streamlit/` into that repo root.
3. Push to GitHub.
4. Connect repo to Hugging Face Space (Streamlit SDK) or run elsewhere.

## 6. Notes

- Do not place backend `GEMINI_API_KEY` in frontend env.
- Frontend only needs backend URL.
- If backend enforces CORS later, allow frontend Space domain.

## 7. Run Backend + UI Together with Docker Compose

From repo root:

```powershell
docker compose up --build
```

Open:

- Backend: `http://127.0.0.1:7860`
- UI: `http://127.0.0.1:8501`

Stop:

```powershell
docker compose down
```
