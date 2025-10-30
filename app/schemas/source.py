from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel

from app.schemas.document import DocumentRead


class SourceBase(BaseModel):
    name: str

    model_config = {
        "from_attributes": True
    }


class SourceCreate(SourceBase):
    pass


class SourceUpdate(BaseModel):
    name: Optional[str] = None
    is_active: Optional[bool] = None


class SourceRead(SourceBase):
    id: int
    is_active: bool
    credat: datetime
    creusr: Optional[int] = None
    upddat: Optional[datetime] = None
    updusr: Optional[int] = None
    creator_email: Optional[str] = None
    updater_email: Optional[str] = None
    documents: List[DocumentRead] = []
