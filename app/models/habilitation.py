from datetime import datetime
from sqlalchemy import Column, Integer, String, Table, ForeignKey, DateTime
from sqlalchemy.orm import relationship

from app.database.database import Base

# Association tables
habilitation_sources = Table(
    "habilitation_sources",
    Base.metadata,
    Column("habilitation_id", Integer, ForeignKey("habilitations.id", ondelete="CASCADE"), primary_key=True),
    Column("source_id", Integer, ForeignKey("sources.id", ondelete="CASCADE"), primary_key=True),
)

user_habilitations = Table(
    "user_habilitations",
    Base.metadata,
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("habilitation_id", Integer, ForeignKey("habilitations.id", ondelete="CASCADE"), primary_key=True),
)


class Habilitation(Base):
    __tablename__ = "habilitations"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), unique=True, nullable=False, index=True)
    description = Column(String(500), nullable=True)

    # Audit fields
    credat = Column(DateTime, default=datetime.utcnow, nullable=False)
    upddat = Column(DateTime, nullable=True, onupdate=datetime.utcnow)

    # Relationships
    sources = relationship("Source", secondary=habilitation_sources, backref="habilitations")
    users = relationship("User", secondary=user_habilitations, backref="habilitations")
