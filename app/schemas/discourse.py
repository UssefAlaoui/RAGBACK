from typing import List, Optional, Dict
from pydantic import BaseModel
from datetime import date

# Topic Schemas
class TopicBase(BaseModel):
    name: str # will be mapped from topic_name
    confidence: float

class TopicCreate(TopicBase):
    pass

class TopicResponse(TopicBase):
    class Config:
        from_attributes = True

# Discourse Schemas
class DiscourseCreate(BaseModel):
    title: str
    date_raw: Optional[str] = None
    date_normalized: Optional[date] = None
    discourse_type: str
    location: Optional[str] = None
    summary: str
    full_text: str
    keywords: Optional[List[str]] = None

class DiscourseResponse(BaseModel):
    id: int
    title: str
    date_normalized: Optional[date]
    discourse_type: str
    location: Optional[str]
    summary: str
    keywords: Optional[List[str]]
    topics: List[TopicResponse] = []
    
    class Config:
        from_attributes = True

class DiscourseListResponse(BaseModel):
    total: int
    discourses: List[DiscourseResponse]

class AskDiscourseResponse(BaseModel):
    answer: str
    source_discourse_ids: List[int]
    source_titles: List[str]
    query_type: str  # "exact", "list", "semantic"
    num_results: int
    chat_id: Optional[int] = None
