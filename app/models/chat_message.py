from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, Boolean
from sqlalchemy.orm import relationship

from app.database.database import Base


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    content = Column(Text, nullable=False)
    message_type = Column(String(20), nullable=False)  # 'question' or 'answer'
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Foreign key to Chat
    chat_id = Column(Integer, ForeignKey("chats.id", ondelete="CASCADE"), nullable=False, index=True)
    chat = relationship("Chat", back_populates="messages")

    # Foreign key to User (who sent the message)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    user = relationship("User", back_populates="chat_messages")

    # Optional: metadata for answers (contexts used, source info, etc.)
    message_metadata = Column(Text, nullable=True)  # JSON string for additional data
