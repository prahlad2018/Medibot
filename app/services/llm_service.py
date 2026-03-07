from __future__ import annotations

from typing import TYPE_CHECKING

from app.core.logger import get_logger

logger = get_logger(__name__)

if TYPE_CHECKING:
    from langchain_google_genai import ChatGoogleGenerativeAI


class LLMService:
    def __init__(self, gemini_api_key: str, chat_model: str):
        self.gemini_api_key = gemini_api_key
        self.chat_model = chat_model
        self._client: ChatGoogleGenerativeAI | None = None

    def _get_client(self) -> ChatGoogleGenerativeAI:
        from langchain_google_genai import ChatGoogleGenerativeAI

        if self._client is None:
            if not self.gemini_api_key:
                raise ValueError("GEMINI_API_KEY is required for Gemini model access.")
            self._client = ChatGoogleGenerativeAI(
                model=self.chat_model,
                temperature=0,
                google_api_key=self.gemini_api_key,
                max_retries=3,
            )
        return self._client

    def get_chat_client(self) -> ChatGoogleGenerativeAI:
        return self._get_client()

    @staticmethod
    def build_medibot_prompt(query: str, context: str) -> str:
        return (
            "You are MediBot, an assistant for symptom guidance.\n"
            "Use only the provided medical context.\n"
            "If context is insufficient, ask a clarifying question.\n"
            "Always add: This is not a medical diagnosis. Please consult a healthcare professional.\n\n"
            f"User Query:\n{query}\n\n"
            f"Retrieved Context:\n{context}\n\n"
            "Answer in clear, concise language with:\n"
            "1) likely condition\n2) why\n3) precautions\n4) when to seek urgent care"
        )

    def invoke(self, prompt: str) -> str:
        client = self._get_client()
        response = client.invoke(prompt)
        content = getattr(response, "content", "")
        text = str(content)
        logger.info("LLM response generated", extra={"extra_fields": {"response_length": len(text)}})
        return text
