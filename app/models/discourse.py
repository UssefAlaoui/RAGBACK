from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Date, DateTime, ForeignKey, Float
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import ARRAY
from pgvector.sqlalchemy import Vector

from app.database.database import Base

class Discourse(Base):
    __tablename__ = "discourse"
    
    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, ForeignKey("sources.id"), nullable=False, index=True)
    title = Column(String(500), nullable=False)
    date_raw = Column(String(50), nullable=True)
    date_normalized = Column(Date, nullable=True, index=True)
    discourse_type = Column(String(100), nullable=False)
    location = Column(String(255), nullable=True)
    summary = Column(Text, nullable=False)
    full_text = Column(Text, nullable=False)
    embedding = Column(Vector(1536), nullable=True)
    keywords = Column(ARRAY(String), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relations
    source = relationship("Source", back_populates="discourses")
    topics = relationship("DiscourseTopics", back_populates="discourse", cascade="all, delete-orphan")
    # chat_contexts = relationship("ChatContext", back_populates="discourse") # To be implemented later if needed
