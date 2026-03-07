from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document

from app.core.logger import get_logger

logger = get_logger(__name__)

if TYPE_CHECKING:
    from langchain_google_genai import GoogleGenerativeAIEmbeddings


class RetrieverService:
    def __init__(self, vectorstore_path: Path, gemini_api_key: str, embedding_model: str):
        self.vectorstore_path = vectorstore_path
        self.gemini_api_key = gemini_api_key
        self.embedding_model = embedding_model
        self._vector_store: FAISS | None = None

    @property
    def is_loaded(self) -> bool:
        return self._vector_store is not None

    def _create_embeddings(self) -> GoogleGenerativeAIEmbeddings:
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        if not self.gemini_api_key:
            raise ValueError("GEMINI_API_KEY is required for embeddings.")
        return GoogleGenerativeAIEmbeddings(
            model=self.embedding_model,
            google_api_key=self.gemini_api_key,
            task_type="retrieval_document",
        )

    def build_index(self, documents: list[Document]) -> None:
        embeddings = self._create_embeddings()
        self._vector_store = FAISS.from_documents(documents, embeddings)
        self.vectorstore_path.parent.mkdir(parents=True, exist_ok=True)
        self._vector_store.save_local(str(self.vectorstore_path))
        logger.info(
            "Built and saved FAISS index",
            extra={"extra_fields": {"index_path": str(self.vectorstore_path), "documents": len(documents)}},
        )

    def load_index(self) -> bool:
        faiss_file = self.vectorstore_path / "index.faiss"
        pkl_file = self.vectorstore_path / "index.pkl"
        if not (faiss_file.exists() and pkl_file.exists()):
            logger.info(
                "FAISS index missing",
                extra={"extra_fields": {"index_path": str(self.vectorstore_path)}},
            )
            return False

        embeddings = self._create_embeddings()
        self._vector_store = FAISS.load_local(
            str(self.vectorstore_path),
            embeddings,
            allow_dangerous_deserialization=True,
        )
        logger.info(
            "Loaded FAISS index",
            extra={"extra_fields": {"index_path": str(self.vectorstore_path)}},
        )
        return True

    def search_with_scores(self, query: str, k: int = 1) -> list[tuple[Document, float]]:
        if self._vector_store is None:
            raise RuntimeError("Vector store is not loaded.")

        results = self._vector_store.similarity_search_with_relevance_scores(query, k=k)
        logger.info(
            "Retrieval completed",
            extra={
                "extra_fields": {
                    "query": query,
                    "k": k,
                    "hits": len(results),
                    "top_score": results[0][1] if results else None,
                    "top_disease": results[0][0].metadata.get("disease") if results else None,
                }
            },
        )
        return results

    def search(self, query: str, k: int = 1) -> list[Document]:
        if self._vector_store is None:
            raise RuntimeError("Vector store is not loaded.")
        return self._vector_store.similarity_search(query, k=k)
