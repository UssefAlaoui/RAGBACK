from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey

from app.database.database import Base

class ImportLog(Base):
    __tablename__ = "import_log"
    
    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, ForeignKey("sources.id"), nullable=False)
    filename = Column(String(255), nullable=False)
    num_discourses = Column(Integer, nullable=False)
    status = Column(String(50), nullable=False)  # "success", "partial", "failed"
    error_log = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # We might want a relationship to Source here too, but it wasn't explicitly requested
