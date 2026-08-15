from sqlalchemy.orm import Session

from app.repositories.document_repository import DocumentRepository
from app.services import embedding_service
from app.exceptions import DocumentNotFoundError
from app.config import get_settings

settings = get_settings()


def _build_explanation(query: str, category: str | None, score: float) -> str:
    # simple templated explanation - good enough given no LLM call here.
    # could be swapped for an actual AI-generated explanation later.
    confidence = "strong" if score >= 0.7 else "moderate" if score >= 0.5 else "weak"
    cat_part = f"in the '{category}' category " if category else ""
    return f"This document has a {confidence} semantic match {cat_part}to the query (score {score})."


class SearchService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = DocumentRepository(db)

    def search(self, query: str, top_k: int | None = None):
        top_k = top_k or settings.SEARCH_TOP_K
        matches = embedding_service.search_similar(query, top_k=top_k)

        results = []
        for match in matches:
            doc = self.repo.get_by_id(match["id"])
            if not doc:
                # doc was deleted from SQL but embedding lingered somehow -
                # skip it rather than error the whole search
                continue
            results.append({
                "document_id": doc.id,
                "title": doc.title,
                "category": doc.category,
                "similarity_score": match["score"],
                "explanation": _build_explanation(query, doc.category, match["score"]),
            })
        return results

    def find_related(self, document_id: str, top_k: int | None = None):
        top_k = top_k or settings.SEARCH_TOP_K
        source_doc = self.repo.get_by_id(document_id)
        if not source_doc:
            raise DocumentNotFoundError(document_id)

        matches = embedding_service.search_similar(
            source_doc.content, top_k=top_k, exclude_id=document_id
        )

        related = []
        for match in matches:
            doc = self.repo.get_by_id(match["id"])
            if not doc:
                continue
            related.append({
                "document_id": doc.id,
                "title": doc.title,
                "similarity_score": match["score"],
                "reason": f"Shares similar content/topic with '{source_doc.title}' "
                          f"(similarity {match['score']}).",
            })
        return related
