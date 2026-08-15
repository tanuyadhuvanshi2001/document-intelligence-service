"""
Handles turning document text into embeddings and storing/querying them
in Chroma. Kept as its own module so the rest of the app doesn't need to
know or care which vector DB / embedding model we're using - if we swap
Chroma for FAISS or pgvector later, only this file changes.
"""
import chromadb
from sentence_transformers import SentenceTransformer

from app.config import get_settings
from app.logging_config import get_logger

settings = get_settings()
logger = get_logger(__name__)

# Loading the model is slow (a few seconds) - we only want to do it once
# per process, not per request. Same idea for the chroma client.
_model = None
_chroma_client = None
_collection = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        logger.info(f"Loading embedding model: {settings.EMBEDDING_MODEL_NAME}")
        _model = SentenceTransformer(settings.EMBEDDING_MODEL_NAME)
    return _model


def _get_collection():
    global _chroma_client, _collection
    if _collection is None:
        _chroma_client = chromadb.PersistentClient(path=settings.CHROMA_PERSIST_DIR)
        _collection = _chroma_client.get_or_create_collection(
            name=settings.CHROMA_COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
    return _collection


def generate_embedding(text: str) -> list[float]:
    model = _get_model()
    # normalize so cosine similarity behaves nicely
    vector = model.encode(text, normalize_embeddings=True)
    return vector.tolist()


def upsert_document_embedding(document_id: str, text: str, title: str, category: str | None):
    """Store/update the embedding for a document. Called after upload/update."""
    embedding = generate_embedding(text)
    collection = _get_collection()
    collection.upsert(
        ids=[document_id],
        embeddings=[embedding],
        metadatas=[{"title": title, "category": category or "uncategorized"}],
        documents=[text[:2000]],  # chroma stores a copy of the text too, trim it
    )


def delete_document_embedding(document_id: str):
    collection = _get_collection()
    try:
        collection.delete(ids=[document_id])
    except Exception as e:
        # not fatal - doc is already gone from the main DB, this is just cleanup
        logger.warning(f"could not delete embedding for {document_id}: {e}")


def search_similar(query_text: str, top_k: int, exclude_id: str | None = None):
    """
    Returns list of dicts: {id, score, metadata}
    score is cosine similarity in [0,1] roughly (1 = identical)
    """
    collection = _get_collection()
    query_embedding = generate_embedding(query_text)

    # ask for a couple extra in case we need to exclude one (related-docs case)
    n_results = top_k + 1 if exclude_id else top_k
    count = collection.count()
    if count == 0:
        return []
    n_results = min(n_results, count)

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=n_results,
    )

    output = []
    ids = results["ids"][0]
    distances = results["distances"][0]
    metadatas = results["metadatas"][0]

    for doc_id, distance, meta in zip(ids, distances, metadatas):
        if exclude_id and doc_id == exclude_id:
            continue
        # chroma returns cosine *distance* -> convert to similarity
        similarity = 1 - distance
        output.append({"id": doc_id, "score": round(similarity, 4), "metadata": meta})

    return output[:top_k]
