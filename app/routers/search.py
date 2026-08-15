from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
import time

from app.database import get_db
from app.schemas import SearchRequest, SearchResponse, RelatedDocumentsResponse
from app.services.search_service import SearchService
from app.exceptions import DocumentNotFoundError
from app.logging_config import get_logger

router = APIRouter(prefix="/documents", tags=["search"])
logger = get_logger(__name__)


@router.post("/search", response_model=SearchResponse)
def search_documents(payload: SearchRequest, db: Session = Depends(get_db)):
    start = time.time()
    service = SearchService(db)
    results = service.search(payload.query)
    elapsed_ms = round((time.time() - start) * 1000, 2)
    logger.info(f"search query='{payload.query}' results={len(results)} took={elapsed_ms}ms")
    return SearchResponse(query=payload.query, results=results)


@router.get("/{document_id}/related", response_model=RelatedDocumentsResponse)
def related_documents(document_id: str, db: Session = Depends(get_db)):
    service = SearchService(db)
    try:
        related = service.find_related(document_id)
    except DocumentNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return RelatedDocumentsResponse(document_id=document_id, related=related)
