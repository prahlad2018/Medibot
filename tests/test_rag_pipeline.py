from langchain_core.documents import Document

from app.services.evaluator import EvaluationResult
from app.services.rag_pipeline import RAGPipelineService


class StubKB:
    def load_datasets(self):
        return None

    def build_documents(self, bundle):
        return [Document(page_content="Disease: Flu", metadata={"disease": "Flu"})]


class StubRetriever:
    is_loaded = True

    def __init__(self):
        self.loaded = True

    def load_index(self):
        return True

    def build_index(self, documents):
        self.loaded = True

    def search_with_scores(self, query, k=1):
        return [(Document(page_content="Disease: Flu\nSymptoms: fever", metadata={"disease": "Flu"}), 0.78)]

    def _create_embeddings(self):
        class E:
            @staticmethod
            def embed_query(text):
                return [float(len(text)), 1.0, 0.0]

        return E()


class StubLLM:
    @staticmethod
    def build_medibot_prompt(query, context):
        return f"Q:{query} C:{context}"

    @staticmethod
    def invoke(prompt):
        return "Possible condition is Flu. This is not a medical diagnosis. Please consult a healthcare professional."


class StubEvaluator:
    @staticmethod
    def evaluate(query, response, query_vector, response_vector):
        return EvaluationResult(
            retrieval_score=0.78,
            retrieval_relevance="HIGH",
            groundedness_score=0.9,
            correctness_score=0.8,
            semantic_similarity=0.7,
            relevance="MEDIUM",
        )


def test_rag_pipeline_predict():
    pipeline = RAGPipelineService(
        kb_service=StubKB(),
        retriever=StubRetriever(),
        llm_service=StubLLM(),
        evaluator=StubEvaluator(),
    )

    out = pipeline.predict("I have fever", evaluate=True)

    assert "Flu" in out.answer
    assert out.retrieved_disease == "Flu"
    assert out.metrics is not None
    assert out.metrics.correctness_score == 0.8
