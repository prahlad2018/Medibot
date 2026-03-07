from langchain_core.documents import Document

from app.services.evaluator import EvaluatorService


class StubRetriever:
    def search_with_scores(self, query, k=1):
        return [(Document(page_content="Disease: Flu", metadata={"disease": "Flu"}), 0.81)]

    def search(self, query, k=1):
        return [Document(page_content="Disease: Flu\nDescription: viral illness", metadata={"disease": "Flu"})]


class StubLLM:
    def __init__(self):
        self.calls = []

    def invoke(self, prompt: str) -> str:
        self.calls.append(prompt)
        if "Groundedness" in prompt:
            return "Groundedness Score: 0.9\nExplanation: good"
        return "Correctness Score: 0.8\nExplanation: plausible"


def test_evaluator_scores_parse_and_labels():
    evaluator = EvaluatorService(retriever=StubRetriever(), llm_service=StubLLM())

    retrieval_score, retrieval_relevance = evaluator.evaluate_retrieval("fever")
    grounded = evaluator.evaluate_groundedness("fever", "likely flu")
    correct = evaluator.evaluate_correctness("fever", "likely flu")
    sim, rel = evaluator.evaluate_semantic_similarity([1, 0, 0], [0.9, 0.1, 0])

    assert retrieval_score == 0.81
    assert retrieval_relevance == "HIGH"
    assert grounded == 0.9
    assert correct == 0.8
    assert 0 <= sim <= 1
    assert rel in {"HIGH", "MEDIUM", "LOW"}
