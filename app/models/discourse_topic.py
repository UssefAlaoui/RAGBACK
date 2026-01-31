from sqlalchemy import Column, Integer, String, ForeignKey, Float
from sqlalchemy.orm import relationship

from app.database.database import Base

class DiscourseTopics(Base):
    __tablename__ = "discourse_topics"
    
    id = Column(Integer, primary_key=True, index=True)
    discourse_id = Column(Integer, ForeignKey("discourse.id"), nullable=False, index=True)
    topic_name = Column(String(255), nullable=False, index=True)
    confidence = Column(Float, nullable=False)  # 0.0-1.0
    
    # Relations
    discourse = relationship("Discourse", back_populates="topics")
