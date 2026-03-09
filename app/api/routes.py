from fastapi import APIRouter, Header, HTTPException, Request

from app.models.schemas import HealthResponse, PredictRequest, PredictResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    pipeline = request.app.state.rag_pipeline
    return HealthResponse(
        status="ok",
        environment=request.app.state.settings.backend_env,
        vectorstore_loaded=pipeline.is_ready,
        multi_agent_ready=pipeline.is_multi_agent_ready,
        details={"startup_error": pipeline.last_startup_error} if pipeline.last_startup_error else None,
    )


@router.post("/predict", response_model=PredictResponse)
def predict(payload: PredictRequest, request: Request, authorization: str | None = Header(default=None)) -> PredictResponse:
    settings = request.app.state.settings
    configured_token = settings.api_auth_token.strip()
    if configured_token:
        expected = f"Bearer {configured_token}"
        if authorization != expected:
            raise HTTPException(status_code=401, detail="Unauthorized. Provide valid Bearer token.")

    pipeline = request.app.state.rag_pipeline
    try:
        return pipeline.predict(payload.query, evaluate=True, thread_id=payload.thread_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Prediction failed: {exc}") from exc
