from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import relationship

from app.database.database import Base


class Source(Base):
    __tablename__ = "sources"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), unique=True, nullable=False, index=True)
    is_active = Column(Boolean, default=True, nullable=False)
    
    # Champs de traçabilité
    creusr = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)  # Créateur
    credat = Column(DateTime, default=datetime.utcnow, nullable=False)  # Date de création
    updusr = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)  # Modificateur
    upddat = Column(DateTime, nullable=True, onupdate=datetime.utcnow)  # Date de modification
    
    # Relations pour les champs de traçabilité
    creator = relationship("User", foreign_keys=[creusr])
    updater = relationship("User", foreign_keys=[updusr])

    # Relations
    documents = relationship("Document", back_populates="source", cascade="all, delete-orphan")
    chats = relationship("Chat", back_populates="source", cascade="all, delete-orphan")
    discourses = relationship("Discourse", back_populates="source", cascade="all, delete-orphan")
