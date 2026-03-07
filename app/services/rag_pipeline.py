from __future__ import annotations

from dataclasses import asdict
from typing import Any

from app.core.logger import get_logger
from app.models.schemas import EvaluationMetrics, PredictResponse
from app.services.evaluator import EvaluatorService
from app.services.knowledge_base import KnowledgeBaseService
from app.services.llm_service import LLMService
from app.services.retriever import RetrieverService

logger = get_logger(__name__)


class RAGPipelineService:
    def __init__(
        self,
        kb_service: KnowledgeBaseService,
        retriever: RetrieverService,
        llm_service: LLMService,
        evaluator: EvaluatorService,
    ):
        self.kb_service = kb_service
        self.retriever = retriever
        self.llm_service = llm_service
        self.evaluator = evaluator
        self.last_startup_error: str | None = None
        self._disease_severity_avg: dict[str, float] = {}
        self._medibot_agent: Any = None

    @property
    def is_ready(self) -> bool:
        return self.retriever.is_loaded

    @property
    def is_multi_agent_ready(self) -> bool:
        return self._medibot_agent is not None

    def initialize(self) -> None:
        """Load vector DB at startup; build if missing and data/api are available."""
        bundle = None
        try:
            if self.retriever.load_index():
                try:
                    bundle = self.kb_service.load_datasets()
                except Exception as exc:
                    logger.warning(
                        "Datasets unavailable for severity map; proceeding with retrieval-only context",
                        extra={"extra_fields": {"error": str(exc)}},
                    )
            else:
                bundle = self.kb_service.load_datasets()
                documents = self.kb_service.build_documents(bundle)
                self.retriever.build_index(documents)

            if bundle is not None:
                self._disease_severity_avg = self.kb_service.build_disease_severity_average(bundle)

            self._medibot_agent = self._build_multi_agent_orchestrator()
            self.last_startup_error = None
        except Exception as exc:
            self.last_startup_error = str(exc)
            logger.error(
                "RAG startup initialization failed",
                extra={"extra_fields": {"error": str(exc)}},
            )

    def _embed_text(self, text: str) -> list[float]:
        embedder = self.retriever._create_embeddings()
        return embedder.embed_query(text)

    @staticmethod
    def _extract_field(document: str, field: str) -> str:
        prefix = f"{field}:"
        for line in document.splitlines():
            if line.strip().startswith(prefix):
                return line.split(":", 1)[1].strip()
        return ""

    @staticmethod
    def _content_to_text(content: Any) -> str:
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            chunks: list[str] = []
            for part in content:
                if isinstance(part, str):
                    chunks.append(part)
                elif isinstance(part, dict):
                    text = part.get("text")
                    if isinstance(text, str):
                        chunks.append(text)
            return "\n".join([c for c in chunks if c])
        return str(content)

    def _find_document_by_disease(self, disease_name: str) -> str:
        normalized = disease_name.strip().lower()
        docs = self.retriever.search(disease_name, k=5)
        if not docs:
            return "No medical information found for the given condition."

        for doc in docs:
            metadata_name = str(doc.metadata.get("disease", "")).strip().lower()
            if metadata_name == normalized:
                return doc.page_content
        return docs[0].page_content

    def _build_multi_agent_orchestrator(self):
        from langchain_core.tools import tool
        from langgraph.checkpoint.memory import MemorySaver
        from langgraph.prebuilt import create_react_agent

        chat_model = self.llm_service.get_chat_client()

        @tool
        def disease_diagnosis_agent(user_input: str) -> str:
            """
            Predicts probable disease from symptoms using vector retrieval.
            Returns the top disease record from the medical knowledge base.
            """
            if len(user_input.split()) < 2:
                return "Please describe your symptoms in more detail."

            docs = self.retriever.search_with_scores(user_input, k=1)
            if not docs or docs[0][1] < 0.3:
                return "I need more details. Do you also have fever, pain, rash, or fatigue?"
            return docs[0][0].page_content

        @tool
        def symptom_severity_agent(disease_name: str) -> str:
            """Returns categorical severity (Low, Medium, High) for a disease."""
            clean_name = disease_name.strip()
            if not clean_name:
                return "Please provide a disease name."

            if clean_name not in self._disease_severity_avg:
                title_name = clean_name.title()
                if title_name in self._disease_severity_avg:
                    clean_name = title_name

            score = self._disease_severity_avg.get(clean_name)
            if score is None:
                return "Severity data not available for this condition."

            if score > 4.5:
                level = "High"
            elif score > 3.0:
                level = "Medium"
            else:
                level = "Low"
            return f"Clinical severity for {clean_name}: {level} (avg severity score: {score:.2f})."

        @tool
        def disease_description_agent(disease_name: str) -> str:
            """Returns simplified disease description from the knowledge base."""
            if not disease_name.strip():
                return "Please provide a disease name."
            doc = self._find_document_by_disease(disease_name)
            description = self._extract_field(doc, "Description")
            if not description:
                return "Description is not available for this condition."
            return f"{disease_name.strip()}: {description}"

        @tool
        def precaution_advisor_agent(disease_name: str) -> str:
            """Returns recommended precautions for a disease."""
            if not disease_name.strip():
                return "Please provide a disease name."
            doc = self._find_document_by_disease(disease_name)
            precautions = self._extract_field(doc, "Precautions")
            if not precautions:
                return "Precaution guidance is not available for this condition."
            return f"Precautions for {disease_name.strip()}: {precautions}"

        system_prompt = (
            "You are MediBot, a medical guidance assistant using ReAct tool orchestration.\n"
            "You have these tools: disease_diagnosis_agent, symptom_severity_agent, "
            "disease_description_agent, precaution_advisor_agent.\n"
            "Rules:\n"
            "1) First diagnose when user provides symptoms.\n"
            "2) For follow-ups like 'is it serious', call symptom_severity_agent with the active diagnosis.\n"
            "3) For follow-ups asking explanation/details, call disease_description_agent.\n"
            "4) For follow-ups asking care/safety/prevention, call precaution_advisor_agent.\n"
            "5) If context is insufficient, ask a concise clarifying question.\n"
            "6) Always end with: This is not a medical diagnosis. Please consult a healthcare professional."
        )

        tools = [
            disease_diagnosis_agent,
            symptom_severity_agent,
            disease_description_agent,
            precaution_advisor_agent,
        ]
        try:
            return create_react_agent(
                model=chat_model,
                tools=tools,
                prompt=system_prompt,
                checkpointer=MemorySaver(),
            )
        except TypeError:
            return create_react_agent(
                model=chat_model,
                tools=tools,
                state_modifier=system_prompt,
                checkpointer=MemorySaver(),
            )

    def _invoke_multi_agent(self, query: str, thread_id: str) -> str:
        if self._medibot_agent is None:
            raise RuntimeError("Multi-agent orchestrator is not initialized.")

        result = self._medibot_agent.invoke(
            {"messages": [{"role": "user", "content": query}]},
            config={"configurable": {"thread_id": thread_id}},
        )
        messages = result.get("messages", [])
        if not messages:
            return "I could not produce a response."
        return self._content_to_text(getattr(messages[-1], "content", ""))

    def predict(self, query: str, evaluate: bool = True, thread_id: str = "default") -> PredictResponse:
        if not self.retriever.is_loaded:
            raise RuntimeError(
                "Vector index is not loaded. Ensure startup can access index/data and GEMINI_API_KEY."
            )

        retrieved = self.retriever.search_with_scores(query, k=1)
        if not retrieved:
            return PredictResponse(answer="I could not find relevant medical context for your query.")

        doc, _ = retrieved[0]
        context = doc.page_content
        if self._medibot_agent is not None:
            answer = self._invoke_multi_agent(query=query, thread_id=thread_id)
        else:
            prompt = self.llm_service.build_medibot_prompt(query, context)
            answer = self.llm_service.invoke(prompt)

        metrics: EvaluationMetrics | None = None
        if evaluate:
            query_vec = self._embed_text(query)
            response_vec = self._embed_text(answer)
            eval_result = self.evaluator.evaluate(query, answer, query_vec, response_vec)
            metrics = EvaluationMetrics(**asdict(eval_result))

        return PredictResponse(
            answer=answer,
            retrieved_disease=doc.metadata.get("disease"),
            context=context,
            metrics=metrics,
            thread_id=thread_id,
        )
