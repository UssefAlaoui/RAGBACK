from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class DocumentBase(BaseModel):
    title: str
    source_id: int  # Required now
    filename: Optional[str] = None
    mime_type: Optional[str] = None
    file_size: Optional[int] = None

    model_config = {
        "from_attributes": True
    }


class DocumentCreate(DocumentBase):
    pass


class DocumentUpdate(BaseModel):
    title: Optional[str] = None
    source_id: Optional[int] = None
    filename: Optional[str] = None
    mime_type: Optional[str] = None
    file_size: Optional[int] = None


class DocumentRead(DocumentBase):
    id: int
    created_at: datetime
    uploaded_by: Optional[int] = None
