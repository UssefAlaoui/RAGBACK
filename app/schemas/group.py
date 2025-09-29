from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class GroupBase(BaseModel):
    name: str
    description: Optional[str] = None

    model_config = {
        "from_attributes": True
    }


class GroupCreate(GroupBase):
    pass


class GroupUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


class GroupRead(GroupBase):
    id: int
    created_at: datetime
