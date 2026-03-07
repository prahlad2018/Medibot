from typing import Any

from pydantic import BaseModel, Field


class PredictRequest(BaseModel):
    query: str = Field(min_length=2, description="User symptom query")
    thread_id: str = Field(default="default", min_length=1, description="Conversation thread id for memory")


class EvaluationMetrics(BaseModel):
    retrieval_score: float | None = None
    retrieval_relevance: str | None = None
    groundedness_score: float | None = None
    correctness_score: float | None = None
    semantic_similarity: float | None = None
    relevance: str | None = None


class PredictResponse(BaseModel):
    answer: str
    retrieved_disease: str | None = None
    context: str | None = None
    metrics: EvaluationMetrics | None = None
    thread_id: str | None = None


class HealthResponse(BaseModel):
    status: str
    environment: str
    vectorstore_loaded: bool
    multi_agent_ready: bool = False
    details: dict[str, Any] | None = None
