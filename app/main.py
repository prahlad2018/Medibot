import logging
import time

from fastapi import FastAPI, Request

from app.api.routes import router
from app.core.config import get_settings
from app.core.logger import configure_logging, get_logger
from app.services.evaluator import EvaluatorService
from app.services.knowledge_base import KnowledgeBaseService
from app.services.llm_service import LLMService
from app.services.rag_pipeline import RAGPipelineService
from app.services.retriever import RetrieverService

logger = get_logger(__name__)


def build_rag_pipeline() -> RAGPipelineService:
    settings = get_settings()
    kb = KnowledgeBaseService(data_dir=settings.data_path)
    retriever = RetrieverService(
        vectorstore_path=settings.vectorstore_dir,
        gemini_api_key=settings.gemini_api_key,
        embedding_model=settings.gemini_embedding_model,
    )
    llm = LLMService(gemini_api_key=settings.gemini_api_key, chat_model=settings.gemini_chat_model)
    evaluator = EvaluatorService(retriever=retriever, llm_service=llm)
    return RAGPipelineService(kb_service=kb, retriever=retriever, llm_service=llm, evaluator=evaluator)


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(level=logging.INFO if settings.backend_env != "development" else logging.DEBUG)

    app = FastAPI(title="MediBot Backend", version="2.0.0")
    app.state.settings = settings
    app.state.rag_pipeline = build_rag_pipeline()

    @app.middleware("http")
    async def request_logging_middleware(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        logger.info(
            "API request",
            extra={
                "extra_fields": {
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "duration_ms": duration_ms,
                }
            },
        )
        return response

    @app.on_event("startup")
    async def startup_event() -> None:
        app.state.rag_pipeline.initialize()

    app.include_router(router)
    return app


app = create_app()
