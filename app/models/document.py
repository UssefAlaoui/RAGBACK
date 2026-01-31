from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, BigInteger, Text
from sqlalchemy.orm import relationship

from app.database.database import Base


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False, index=True)
    uploaded_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    uploader = relationship("User", foreign_keys=[uploaded_by], back_populates="uploaded_documents")
    
    # Champs de traçabilité
    creusr = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)  # Créateur
    credat = Column(DateTime, default=datetime.utcnow, nullable=False)  # Date de création
    updusr = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)  # Modificateur
    upddat = Column(DateTime, nullable=True, onupdate=datetime.utcnow)  # Date de modification
    
    # Relations pour les champs de traçabilité
    creator = relationship("User", foreign_keys=[creusr])
    updater = relationship("User", foreign_keys=[updusr])
    # Foreign key to Source
    source_id = Column(Integer, ForeignKey("sources.id", ondelete="CASCADE"), nullable=False, index=True)
    source = relationship("Source", back_populates="documents")
    filename = Column(String(255), nullable=True)
    mime_type = Column(String(100), nullable=True)
    file_size = Column(BigInteger, nullable=True)
    file_hash = Column(String(64), nullable=True, index=True)  # Hash SHA256 du contenu du fichier

    # Relationship to chunks; cascade delete to remove chunks when document is deleted
    chunks = relationship(
        "DocumentChunk",
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
