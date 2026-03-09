from fastapi.testclient import TestClient

from app.main import create_app
from app.models.schemas import PredictResponse


class StubPipeline:
    is_ready = True
    is_multi_agent_ready = True
    last_startup_error = None

    def initialize(self):
        pass

    def predict(self, query: str, evaluate: bool = True, thread_id: str = "default"):
        return PredictResponse(
            answer="Test answer",
            retrieved_disease="Flu",
            context="Disease: Flu",
            metrics=None,
            thread_id=thread_id,
        )


def test_health_and_predict_endpoints():
    app = create_app()
    app.state.rag_pipeline = StubPipeline()

    client = TestClient(app)

    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"
    assert h.json()["multi_agent_ready"] is True

    p = client.post("/predict", json={"query": "I have fever"})
    assert p.status_code == 200
    assert p.json()["answer"] == "Test answer"


def test_predict_auth_when_token_configured():
    app = create_app()
    app.state.rag_pipeline = StubPipeline()
    app.state.settings.api_auth_token = "secret123"
    client = TestClient(app)

    no_auth = client.post("/predict", json={"query": "I have fever"})
    assert no_auth.status_code == 401

    wrong_auth = client.post(
        "/predict",
        json={"query": "I have fever"},
        headers={"Authorization": "Bearer wrong"},
    )
    assert wrong_auth.status_code == 401

    ok = client.post(
        "/predict",
        json={"query": "I have fever"},
        headers={"Authorization": "Bearer secret123"},
    )
    assert ok.status_code == 200
