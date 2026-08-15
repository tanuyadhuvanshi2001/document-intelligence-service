from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import DocumentCreate, DocumentUpdate, DocumentOut, DocumentListOut
from app.services.document_service import DocumentService
from app.exceptions import DocumentNotFoundError, DuplicateDocumentError, EmptyDocumentError
from app.logging_config import get_logger

router = APIRouter(prefix="/documents", tags=["documents"])
logger = get_logger(__name__)


@router.post("", response_model=DocumentOut, status_code=201)
def upload_document(payload: DocumentCreate, db: Session = Depends(get_db)):
    service = DocumentService(db)
    try:
        return service.upload_document(payload)
    except EmptyDocumentError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except DuplicateDocumentError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(document_id: str, db: Session = Depends(get_db)):
    service = DocumentService(db)
    try:
        return service.get_document(document_id)
    except DocumentNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.put("/{document_id}", response_model=DocumentOut)
def update_document(document_id: str, payload: DocumentUpdate, db: Session = Depends(get_db)):
    service = DocumentService(db)
    try:
        return service.update_document(document_id, payload)
    except DocumentNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.delete("/{document_id}", status_code=204)
def delete_document(document_id: str, db: Session = Depends(get_db)):
    service = DocumentService(db)
    try:
        service.delete_document(document_id)
    except DocumentNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("", response_model=DocumentListOut)
def list_documents(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    service = DocumentService(db)
    items, total = service.list_documents(page, page_size)
    return DocumentListOut(total=total, page=page, page_size=page_size, items=items)
