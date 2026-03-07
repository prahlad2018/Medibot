from pathlib import Path

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from app.services.retriever import RetrieverService


class FakeEmbeddings(Embeddings):
    def embed_documents(self, texts):
        return [self._embed(t) for t in texts]

    def embed_query(self, text):
        return self._embed(text)

    @staticmethod
    def _embed(text):
        length = float(len(text))
        vowels = float(sum(c in "aeiouAEIOU" for c in text))
        spaces = float(text.count(" "))
        return [length, vowels, spaces]


def test_retriever_search_with_scores(tmp_path):
    docs = [
        Document(page_content="Disease: Flu\nSymptoms: fever cough", metadata={"disease": "Flu"}),
        Document(page_content="Disease: Migraine\nSymptoms: headache nausea", metadata={"disease": "Migraine"}),
    ]

    index = FAISS.from_documents(docs, FakeEmbeddings())

    retriever = RetrieverService(
        vectorstore_path=Path(tmp_path) / "index",
        gemini_api_key="x",
        embedding_model="fake",
    )
    retriever._vector_store = index

    results = retriever.search_with_scores("fever and cough", k=1)

    assert len(results) == 1
    assert results[0][0].metadata["disease"] in {"Flu", "Migraine"}
