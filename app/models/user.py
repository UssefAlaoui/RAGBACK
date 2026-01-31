from datetime import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship

from app.database.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    role = Column(String(50), default="user", nullable=False)  # 'user' ou 'admin'
    
    # Champs de traçabilité
    creusr = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)  # Créateur
    credat = Column(DateTime, default=datetime.utcnow, nullable=False)  # Date de création
    updusr = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)  # Modificateur
    upddat = Column(DateTime, nullable=True, onupdate=datetime.utcnow)  # Date de modification
    last_login = Column(DateTime, nullable=True)  # Dernière connexion de l'utilisateur
    
    # Relations pour les champs de traçabilité
    creator = relationship("User", foreign_keys=[creusr], remote_side=[id], post_update=True)
    updater = relationship("User", foreign_keys=[updusr], remote_side=[id], post_update=True)
    
    # Relations
    uploaded_documents = relationship("Document", foreign_keys="[Document.uploaded_by]", back_populates="uploader")
    chats = relationship("Chat", back_populates="user", cascade="all, delete-orphan")
    chat_messages = relationship("ChatMessage", back_populates="user", cascade="all, delete-orphan")
    permissions = relationship("UserPermission", foreign_keys="UserPermission.user_id", back_populates="user", cascade="all, delete-orphan")
