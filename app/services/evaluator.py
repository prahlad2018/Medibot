from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from app.core.logger import get_logger
from app.services.llm_service import LLMService
from app.services.retriever import RetrieverService

logger = get_logger(__name__)


@dataclass
class EvaluationResult:
    retrieval_score: float | None = None
    retrieval_relevance: str | None = None
    groundedness_score: float | None = None
    correctness_score: float | None = None
    semantic_similarity: float | None = None
    relevance: str | None = None


class EvaluatorService:
    def __init__(self, retriever: RetrieverService, llm_service: LLMService):
        self.retriever = retriever
        self.llm_service = llm_service

    @staticmethod
    def _extract_score(text: str, label: str) -> float:
        match = re.search(rf"{re.escape(label)}\s*[:(]?\s*([0-9]*\.?[0-9]+)", text, flags=re.IGNORECASE)
        return float(match.group(1)) if match else 0.0

    @staticmethod
    def _label(score: float, high: float, medium: float) -> str:
        if score > high:
            return "HIGH"
        if score > medium:
            return "MEDIUM"
        return "LOW"

    def evaluate_retrieval(self, query: str) -> tuple[float | None, str | None]:
        results = self.retriever.search_with_scores(query, k=1)
        if not results:
            return None, None
        score = float(results[0][1])
        return score, self._label(score, high=0.6, medium=0.4)

    def evaluate_groundedness(self, query: str, response: str) -> float:
        docs = self.retriever.search(query, k=1)
        context = docs[0].page_content if docs else ""
        prompt = (
            "You are a strict medical evaluator.\n"
            f"Retrieved Context:\n{context}\n\n"
            f"Model Response:\n{response}\n\n"
            "Output only:\nGroundedness Score: <0 to 1>\nExplanation: <short>"
        )
        result = self.llm_service.invoke(prompt)
        score = self._extract_score(result, "Groundedness Score")
        return max(0.0, min(1.0, score))

    def evaluate_correctness(self, query: str, response: str) -> float:
        prompt = (
            "You are a strict medical evaluator.\n"
            f"User Query:\n{query}\n\n"
            f"AI Response:\n{response}\n\n"
            "Output only:\nCorrectness Score: <0 to 1>\nExplanation: <short>"
        )
        result = self.llm_service.invoke(prompt)
        score = self._extract_score(result, "Correctness Score")
        return max(0.0, min(1.0, score))

    @staticmethod
    def evaluate_semantic_similarity(query_vector: list[float], response_vector: list[float]) -> tuple[float, str]:
        similarity = float(cosine_similarity([query_vector], [response_vector])[0][0])
        if np.isnan(similarity):
            similarity = 0.0
        label = "HIGH" if similarity > 0.75 else "MEDIUM" if similarity > 0.5 else "LOW"
        return round(similarity, 3), label

    def evaluate(self, query: str, response: str, query_vector: list[float], response_vector: list[float]) -> EvaluationResult:
        retrieval_score, retrieval_relevance = self.evaluate_retrieval(query)
        groundedness_score = self.evaluate_groundedness(query, response)
        correctness_score = self.evaluate_correctness(query, response)
        semantic_similarity, relevance = self.evaluate_semantic_similarity(query_vector, response_vector)

        result = EvaluationResult(
            retrieval_score=retrieval_score,
            retrieval_relevance=retrieval_relevance,
            groundedness_score=groundedness_score,
            correctness_score=correctness_score,
            semantic_similarity=semantic_similarity,
            relevance=relevance,
        )

        logger.info(
            "Evaluation completed",
            extra={
                "extra_fields": {
                    "retrieval_score": retrieval_score,
                    "retrieval_relevance": retrieval_relevance,
                    "groundedness_score": groundedness_score,
                    "correctness_score": correctness_score,
                    "semantic_similarity": semantic_similarity,
                    "relevance": relevance,
                }
            },
        )
        return result
