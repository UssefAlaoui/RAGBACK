from datetime import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import expression

from app.database.database import Base


class UserPermission(Base):
    __tablename__ = "user_permissions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    menu_item = Column(String(100), nullable=False, index=True)  # dashboard, users, sources, knowledge-base, habilitations, chat
    can_access = Column(Boolean, default=False, nullable=False)
    
    # Champs de traçabilité
    creusr = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)  # Créateur
    credat = Column(DateTime, default=datetime.utcnow, nullable=False)  # Date de création
    updusr = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)  # Modificateur
    upddat = Column(DateTime, nullable=True, onupdate=datetime.utcnow)  # Date de modification
    
    # Relations
    user = relationship("User", foreign_keys=[user_id], back_populates="permissions")
    creator = relationship("User", foreign_keys=[creusr], remote_side="User.id", post_update=True)
    updater = relationship("User", foreign_keys=[updusr], remote_side="User.id", post_update=True)

    # Ajout des contraintes pour éviter les doublons
    __table_args__ = (
        {"sqlite_autoincrement": True}
    )
