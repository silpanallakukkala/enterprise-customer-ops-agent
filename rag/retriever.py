from pathlib import Path
from typing import Any

import chromadb
from sentence_transformers import CrossEncoder, SentenceTransformer


ROOT_DIR = Path(__file__).resolve().parents[1]
CHROMA_DIR = ROOT_DIR / "data" / "chroma_db"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
COLLECTION_NAME = "customer_policy_docs"

_embedding_model: SentenceTransformer | None = None
_reranker: CrossEncoder | None = None


def _get_embedding_model() -> SentenceTransformer:
    global _embedding_model
    if _embedding_model is None:
        _embedding_model = SentenceTransformer(EMBEDDING_MODEL)
    return _embedding_model


def _get_reranker() -> CrossEncoder:
    global _reranker
    if _reranker is None:
        _reranker = CrossEncoder(RERANKER_MODEL)
    return _reranker


def retrieve_policy_docs(query: str, top_k: int = 3) -> list[dict[str, Any]]:
    """Retrieve policy chunks, rerank top candidates, and return source citations."""
    normalized_query = query.strip()
    if not normalized_query:
        return []
    if top_k < 1:
        raise ValueError("top_k must be at least 1")
    if not CHROMA_DIR.exists():
        raise FileNotFoundError(
            f"ChromaDB not found at {CHROMA_DIR}. Run: python rag/ingest.py"
        )

    query_embedding = _get_embedding_model().encode(
        normalized_query,
        normalize_embeddings=True,
        show_progress_bar=False,
    ).tolist()
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    collection = client.get_collection(COLLECTION_NAME)
    candidates = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(10, max(top_k, 10)),
        include=["documents", "metadatas", "distances"],
    )

    documents = candidates["documents"][0]
    metadatas = candidates["metadatas"][0]
    distances = candidates["distances"][0]
    if not documents:
        return []

    reranker_scores = _get_reranker().predict(
        [(normalized_query, document) for document in documents]
    )
    ranked = sorted(
        zip(documents, metadatas, distances, reranker_scores),
        key=lambda item: float(item[3]),
        reverse=True,
    )

    return [
        {
            "text": document,
            "source": metadata.get("source", "unknown"),
            "section": metadata.get("section", "Document"),
            "rerank_score": float(score),
            "retrieval_distance": float(distance),
        }
        for document, metadata, distance, score in ranked[:top_k]
    ]

