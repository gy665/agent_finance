from pathlib import Path
import yaml
from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings
from sentence_transformers import CrossEncoder


class TwoStageRetriever:
    """Moteur RAG en 2 étages : Rappel dense (FAISS) puis Reclassement (Cross-Encoder)."""

    def __init__(self, config_path: str = "configs/rag_config.yaml"):
        cfg = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
        self.top_k = cfg["retrieval"]["top_k_candidates"]
        self.top_n = cfg["retrieval"]["top_n_rerank"]
        index_dir = Path(cfg["index_output_dir"])

        if not index_dir.exists():
            raise FileNotFoundError(
                f"Index FAISS introuvable dans {index_dir}. Exécutez d'abord `python -m src.rag.indexer`."
            )

        self.embeddings = HuggingFaceEmbeddings(
            model_name=cfg["models"]["bi_encoder"],
            model_kwargs={"device": cfg["models"]["device"]},
            encode_kwargs={"normalize_embeddings": True},
        )
        self.vectorstore = FAISS.load_local(
            str(index_dir),
            self.embeddings,
            allow_dangerous_deserialization=True,
        )
        self.cross_encoder = CrossEncoder(
            cfg["models"]["cross_encoder"],
            device=cfg["models"]["device"],
        )

    def search(self, query: str) -> list[dict]:
        # Étage 1 : Rappel (k candidats FAISS)
        candidates = self.vectorstore.similarity_search_with_score(query, k=self.top_k)
        if not candidates:
            return []

        # Étage 2 : Précision (reclassement Cross-Encoder)
        pairs = [(query, doc.page_content) for doc, _ in candidates]
        rerank_scores = self.cross_encoder.predict(pairs)

        ranked = []
        for (doc, dense_dist), ce_score in zip(candidates, rerank_scores):
            ranked.append({
                "content": doc.page_content,
                "metadata": doc.metadata,
                "dense_distance": float(dense_dist),
                "rerank_score": float(ce_score),
            })

        ranked.sort(key=lambda x: x["rerank_score"], reverse=True)
        return ranked[: self.top_n]