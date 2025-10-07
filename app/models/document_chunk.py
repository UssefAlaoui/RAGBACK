from datetime import datetime
from typing import Optional

from sqlalchemy import Column, String, DateTime, JSON, Text
from sqlalchemy.dialects.postgresql import UUID
from pgvector.sqlalchemy import Vector
import uuid

from app.database.database import Base


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    doc_hash = Column(String(64), index=True, nullable=False)
    content = Column(Text, nullable=False)
    source = Column(String(255), index=True, nullable=False)  # Source séparée pour filtrage
    meta = Column(JSON, nullable=True)  # renamed from 'metadata' (reserved by SQLAlchemy)
    embedding = Column(Vector(1536), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
