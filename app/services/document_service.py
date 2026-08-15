from sqlalchemy.orm import Session

from app.models import Document, DocumentStatus
from app.schemas import DocumentCreate, DocumentUpdate
from app.repositories.document_repository import DocumentRepository
from app.exceptions import DocumentNotFoundError, DuplicateDocumentError, EmptyDocumentError
from app.services import ai_service, embedding_service
from app.logging_config import get_logger

logger = get_logger(__name__)


class DocumentService:
    def __init__(self, db: Session):
        self.repo = DocumentRepository(db)

    def upload_document(self, data: DocumentCreate) -> Document:
        if not data.content.strip():
            raise EmptyDocumentError("Document content is empty")

        existing = self.repo.get_by_title(data.title)
        if existing:
            raise DuplicateDocumentError(data.title)

        doc = Document(
            title=data.title,
            category=data.category,
            description=data.description,
            content=data.content,
            status=DocumentStatus.PENDING,
        )
        doc = self.repo.create(doc)

        # run the AI pipeline right after create. for a real 1M-doc system
        # this would be pushed to a background worker (celery/rq) instead
        # of blocking the request - noted in the README under scaling.
        self._run_ai_pipeline(doc)

        return doc

    def _run_ai_pipeline(self, doc: Document):
        try:
            ai_result = ai_service.generate_summary_and_category(doc.content)
            doc.ai_summary = ai_result["summary"]
            # only overwrite category if user didn't already set one manually
            if not doc.category:
                doc.category = ai_result["category"]

            embedding_service.upsert_document_embedding(
                document_id=doc.id,
                text=doc.content,
                title=doc.title,
                category=doc.category,
            )

            doc.status = DocumentStatus.PROCESSED
            self.repo.update(doc)
        except Exception as e:
            logger.error(f"AI pipeline failed for document {doc.id}: {e}")
            doc.status = DocumentStatus.FAILED
            self.repo.update(doc)

    def get_document(self, document_id: str) -> Document:
        doc = self.repo.get_by_id(document_id)
        if not doc:
            raise DocumentNotFoundError(document_id)
        return doc

    def update_document(self, document_id: str, data: DocumentUpdate) -> Document:
        doc = self.get_document(document_id)

        if data.title is not None:
            doc.title = data.title
        if data.category is not None:
            doc.category = data.category
        if data.description is not None:
            doc.description = data.description

        doc = self.repo.update(doc)

        # metadata changed (title/category) -> keep the vector store's
        # metadata in sync too
        embedding_service.upsert_document_embedding(
            document_id=doc.id, text=doc.content, title=doc.title, category=doc.category
        )
        return doc

    def delete_document(self, document_id: str) -> None:
        doc = self.get_document(document_id)
        embedding_service.delete_document_embedding(doc.id)
        self.repo.delete(doc)

    def list_documents(self, page: int, page_size: int):
        return self.repo.list_paginated(page, page_size)
