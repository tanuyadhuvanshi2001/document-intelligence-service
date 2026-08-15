import uuid
import enum
from datetime import datetime

from sqlalchemy import Column, String, Text, DateTime, Enum
from app.database import Base


class DocumentStatus(str, enum.Enum):
    PENDING = "pending"          # uploaded, AI processing not done yet
    PROCESSED = "processed"      # embeddings + summary + category done
    FAILED = "failed"            # AI processing failed even after retries


def generate_uuid():
    return str(uuid.uuid4())


class Document(Base):
    __tablename__ = "documents"

    id = Column(String, primary_key=True, default=generate_uuid)
    title = Column(String(255), nullable=False)
    category = Column(String(100), nullable=True)  # filled by AI/rule-based fallback
    description = Column(Text, nullable=True)
    content = Column(Text, nullable=False)

    ai_summary = Column(Text, nullable=True)
    status = Column(Enum(DocumentStatus), default=DocumentStatus.PENDING, nullable=False)

    uploaded_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
