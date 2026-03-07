from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from langchain_core.documents import Document


@dataclass
class DataBundle:
    symptom_disease: pd.DataFrame
    description: pd.DataFrame
    precaution: pd.DataFrame
    severity: pd.DataFrame


class KnowledgeBaseService:
    """Loads and transforms the notebook datasets into RAG-ready documents."""

    def __init__(self, data_dir: Path):
        self.data_dir = data_dir

    def _resolve_csv(self, *candidates: str) -> Path:
        for name in candidates:
            path = self.data_dir / name
            if path.exists():
                return path
        raise FileNotFoundError(f"None of the expected files exist: {candidates}")

    def load_datasets(self) -> DataBundle:
        symptom_disease_path = self._resolve_csv("dataset.csv")
        description_path = self._resolve_csv("symptom_Description.csv", "symptom_description.csv")
        precaution_path = self._resolve_csv("symptom_precaution.csv")
        severity_path = self._resolve_csv("Symptom-severity.csv", "symptom_severity.csv")

        return DataBundle(
            symptom_disease=pd.read_csv(symptom_disease_path),
            description=pd.read_csv(description_path),
            precaution=pd.read_csv(precaution_path),
            severity=pd.read_csv(severity_path),
        )

    @staticmethod
    def clean_text(text: object) -> object:
        if pd.isna(text):
            return text
        return str(text).replace("_", " ").strip().lower()

    def _standardize(self, bundle: DataBundle) -> DataBundle:
        symptom_cols = [c for c in bundle.symptom_disease.columns if "Symptom" in c]
        for col in symptom_cols:
            bundle.symptom_disease[col] = bundle.symptom_disease[col].apply(self.clean_text)

        bundle.symptom_disease["Disease"] = bundle.symptom_disease["Disease"].astype(str).str.strip()
        bundle.description["Disease"] = bundle.description["Disease"].astype(str).str.strip()
        bundle.precaution["Disease"] = bundle.precaution["Disease"].astype(str).str.strip()
        bundle.severity["Symptom"] = bundle.severity["Symptom"].apply(self.clean_text)
        return bundle

    def _build_kb_dataframe(self, bundle: DataBundle) -> pd.DataFrame:
        symptom_cols = [c for c in bundle.symptom_disease.columns if "Symptom" in c]
        melted = bundle.symptom_disease.melt(
            id_vars=["Disease"],
            value_vars=symptom_cols,
            value_name="Symptom",
        ).dropna(subset=["Symptom"])

        disease_symptoms = (
            melted.groupby("Disease")["Symptom"]
            .apply(lambda x: ", ".join(sorted(set(x.tolist()))))
            .reset_index()
        )

        precaution_cols = [
            c for c in ["Precaution_1", "Precaution_2", "Precaution_3", "Precaution_4"] if c in bundle.precaution.columns
        ]
        if precaution_cols:
            bundle.precaution["Precautions"] = bundle.precaution[precaution_cols].apply(
                lambda row: ", ".join([str(v) for v in row if pd.notna(v)]), axis=1
            )
        else:
            bundle.precaution["Precautions"] = ""

        kb = disease_symptoms.merge(bundle.description, on="Disease", how="left")
        kb = kb.merge(bundle.precaution[["Disease", "Precautions"]], on="Disease", how="left")

        if "Description" not in kb.columns:
            kb["Description"] = ""
        kb["Description"] = kb["Description"].fillna("")
        kb["Precautions"] = kb["Precautions"].fillna("")

        return kb

    def build_documents(self, bundle: DataBundle) -> list[Document]:
        bundle = self._standardize(bundle)
        kb = self._build_kb_dataframe(bundle)

        docs: list[Document] = []
        for _, row in kb.iterrows():
            text = (
                f"Disease: {row['Disease']}\n"
                f"Symptoms: {row['Symptom']}\n"
                f"Description: {row['Description']}\n"
                f"Precautions: {row['Precautions']}"
            )
            docs.append(Document(page_content=text, metadata={"disease": row["Disease"]}))
        return docs

    def build_disease_severity_average(self, bundle: DataBundle) -> dict[str, float]:
        symptom_cols = [c for c in bundle.symptom_disease.columns if "Symptom" in c]
        melted = bundle.symptom_disease.melt(
            id_vars=["Disease"],
            value_vars=symptom_cols,
            value_name="Symptom",
        ).dropna(subset=["Symptom"])

        merged = melted.merge(bundle.severity, on="Symptom", how="left")
        if "weight" not in merged.columns:
            merged["weight"] = 1.0
        merged["weight"] = merged["weight"].fillna(1.0)

        series = merged.groupby("Disease")["weight"].mean()
        return {k: float(v) for k, v in series.items()}
