import os
import ast
import json
import uuid
from typing import Any

import requests
import streamlit as st

st.set_page_config(page_title="MediBot Chat UI", page_icon=":stethoscope:", layout="centered")

DEFAULT_BACKEND_URL = os.getenv("MEDIBOT_BACKEND_URL", "http://127.0.0.1:8000")
DEFAULT_API_TOKEN = os.getenv("MEDIBOT_API_TOKEN", "")
REQUEST_TIMEOUT_SECONDS = 60


def get_backend_url() -> str:
    return st.session_state.get("backend_url", DEFAULT_BACKEND_URL).rstrip("/")


def initialize_session_state() -> None:
    if "thread_id" not in st.session_state:
        st.session_state["thread_id"] = f"streamlit_{uuid.uuid4().hex[:10]}"
    if "messages" not in st.session_state:
        st.session_state["messages"] = [
            {
                "role": "assistant",
                "content": "Hello, I am MediBot. Describe your symptoms and I will help.",
            }
        ]
    if "backend_url" not in st.session_state:
        st.session_state["backend_url"] = DEFAULT_BACKEND_URL
    if "api_token" not in st.session_state:
        st.session_state["api_token"] = DEFAULT_API_TOKEN


def call_backend(query: str, backend_url: str, thread_id: str, api_token: str = "") -> dict[str, Any]:
    url = f"{backend_url}/predict"
    payload = {"query": query, "thread_id": thread_id}
    headers = {}
    if api_token.strip():
        headers["Authorization"] = f"Bearer {api_token.strip()}"

    response = requests.post(url, json=payload, headers=headers, timeout=REQUEST_TIMEOUT_SECONDS)
    if response.status_code >= 400:
        error_detail = ""
        try:
            err_json = response.json()
            error_detail = err_json.get("detail", "")
        except ValueError:
            error_detail = response.text
        raise RuntimeError(f"Backend error ({response.status_code}): {error_detail}")

    try:
        return response.json()
    except ValueError as exc:
        raise RuntimeError("Backend returned non-JSON response.") from exc


def _extract_text(payload: Any) -> str:
    if payload is None:
        return ""
    if isinstance(payload, str):
        return payload
    if isinstance(payload, dict):
        if isinstance(payload.get("text"), str):
            return payload["text"]
        parts = []
        for value in payload.values():
            text = _extract_text(value)
            if text:
                parts.append(text)
        return "\n".join(parts)
    if isinstance(payload, list):
        parts = []
        for item in payload:
            text = _extract_text(item)
            if text:
                parts.append(text)
        return "\n".join(parts)
    return str(payload)


def normalize_answer(answer: Any) -> str:
    # Standard clean response path
    if isinstance(answer, (list, dict)):
        normalized = _extract_text(answer).strip()
        return normalized or "No answer returned from backend."

    if not isinstance(answer, str):
        return str(answer)

    raw = answer.strip()
    if not raw:
        return "No answer returned from backend."

    # Some SDK responses arrive as a serialized Python list/dict with text blocks.
    if raw.startswith("[{") or raw.startswith("{"):
        for parser in (json.loads, ast.literal_eval):
            try:
                parsed = parser(raw)
                normalized = _extract_text(parsed).strip()
                if normalized:
                    return normalized
            except Exception:
                continue

    return raw


def main() -> None:
    initialize_session_state()

    st.title("MediBot Chat UI")
    st.caption("Streamlit frontend connected to your deployed FastAPI backend.")

    with st.sidebar:
        st.subheader("Connection")
        st.text_input("Backend URL", key="backend_url", help="Example: https://<space-name>.hf.space")
        st.text_input("API Token (optional)", key="api_token", type="password")
        st.write(f"Thread ID: `{st.session_state['thread_id']}`")
        if st.button("Start New Conversation"):
            st.session_state["thread_id"] = f"streamlit_{uuid.uuid4().hex[:10]}"
            st.session_state["messages"] = [
                {
                    "role": "assistant",
                    "content": "New conversation started. Please share your symptoms.",
                }
            ]
            st.rerun()

    for message in st.session_state["messages"]:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    user_prompt = st.chat_input("Type your symptoms or follow-up question...")
    if not user_prompt:
        return

    st.session_state["messages"].append({"role": "user", "content": user_prompt})
    with st.chat_message("user"):
        st.markdown(user_prompt)

    with st.chat_message("assistant"):
        with st.spinner("MediBot is thinking..."):
            try:
                result = call_backend(
                    query=user_prompt,
                    backend_url=get_backend_url(),
                    thread_id=st.session_state["thread_id"],
                    api_token=st.session_state.get("api_token", ""),
                )
                answer = normalize_answer(result.get("answer", ""))
                st.markdown(answer)

                metrics = result.get("metrics")
                if metrics:
                    with st.expander("Evaluation Metrics"):
                        st.json(metrics)
            except requests.exceptions.RequestException as exc:
                st.error(f"Network/API connection error: {exc}")
                answer = "I could not reach the backend. Please check backend URL and availability."
                st.markdown(answer)
            except Exception as exc:
                st.error(str(exc))
                answer = "An unexpected error occurred while processing your request."
                st.markdown(answer)

    st.session_state["messages"].append({"role": "assistant", "content": answer})


if __name__ == "__main__":
    main()
