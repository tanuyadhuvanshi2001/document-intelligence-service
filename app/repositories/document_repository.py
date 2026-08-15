from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models import Document


class DocumentRepository:
    """
    Keeps SQLAlchemy-specific code in one place. Services shouldn't
    need to know about sessions/queries directly.
    """

    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, document_id: str) -> Document | None:
        return self.db.query(Document).filter(Document.id == document_id).first()

    def get_by_title(self, title: str) -> Document | None:
        return self.db.query(Document).filter(func.lower(Document.title) == title.lower()).first()

    def create(self, document: Document) -> Document:
        self.db.add(document)
        self.db.commit()
        self.db.refresh(document)
        return document

    def update(self, document: Document) -> Document:
        self.db.commit()
        self.db.refresh(document)
        return document

    def delete(self, document: Document) -> None:
        self.db.delete(document)
        self.db.commit()

    def list_paginated(self, page: int, page_size: int):
        query = self.db.query(Document).order_by(Document.uploaded_at.desc())
        total = query.count()
        items = query.offset((page - 1) * page_size).limit(page_size).all()
        return items, total
