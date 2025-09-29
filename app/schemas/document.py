from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class DocumentBase(BaseModel):
    title: str
    group_id: int

    model_config = {
        "from_attributes": True
    }


class DocumentCreate(DocumentBase):
    pass


class DocumentUpdate(BaseModel):
    title: Optional[str] = None
    group_id: Optional[int] = None


class DocumentRead(DocumentBase):
    id: int
    created_at: datetime
    uploaded_by: Optional[int] = None
