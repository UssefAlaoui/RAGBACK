from typing import List, Optional
from pydantic import BaseModel


class HabilitationBase(BaseModel):
    name: str
    description: Optional[str] = None

    model_config = {
        "from_attributes": True
    }


class HabilitationCreate(HabilitationBase):
    pass


class HabilitationUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


class HabilitationRead(HabilitationBase):
    id: int
    user_ids: list[int] = []
    source_ids: list[int] = []


class HabilitationAttachSources(BaseModel):
    source_ids: List[int]


class HabilitationAssignToUser(BaseModel):
    habilitation_ids: List[int]
