from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, field_validator

from app.models import DocumentStatus


class DocumentCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    category: Optional[str] = None
    description: Optional[str] = None
    content: str = Field(..., min_length=1)

    @field_validator("content")
    @classmethod
    def content_not_blank(cls, v):
        if not v.strip():
            raise ValueError("content cannot be empty/whitespace only")
        return v


class DocumentUpdate(BaseModel):
    # everything optional - this is a PATCH-style update
    title: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None


class DocumentOut(BaseModel):
    id: str
    title: str
    category: Optional[str]
    description: Optional[str]
    content: str
    ai_summary: Optional[str]
    status: DocumentStatus
    uploaded_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DocumentListOut(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[DocumentOut]


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1)

    @field_validator("query")
    @classmethod
    def query_not_blank(cls, v):
        if not v.strip():
            raise ValueError("search query cannot be blank")
        return v


class SearchResultItem(BaseModel):
    document_id: str
    title: str
    category: Optional[str]
    similarity_score: float
    explanation: str


class SearchResponse(BaseModel):
    query: str
    results: List[SearchResultItem]


class RelatedDocumentItem(BaseModel):
    document_id: str
    title: str
    similarity_score: float
    reason: str


class RelatedDocumentsResponse(BaseModel):
    document_id: str
    related: List[RelatedDocumentItem]


class HealthResponse(BaseModel):
    status: str
    database: str
    ai_service: str
    vector_database: str
    uptime_seconds: float
