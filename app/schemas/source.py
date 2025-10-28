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
    created_at: datetime
    documents: List[DocumentRead] = []
