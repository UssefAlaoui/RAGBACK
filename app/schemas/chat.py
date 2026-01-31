from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel


class ChatMessageBase(BaseModel):
    content: str
    message_type: str  # 'question' or 'answer'
    message_metadata: Optional[str] = None

    model_config = {
        "from_attributes": True
    }


class ChatMessageCreate(ChatMessageBase):
    chat_id: int
    # user_id is automatically set from authenticated user


class ChatMessageRead(ChatMessageBase):
    id: int
    created_at: datetime
    chat_id: int
    user_id: int


class ChatBase(BaseModel):
    title: Optional[str] = None

    model_config = {
        "from_attributes": True
    }


class ChatCreate(ChatBase):
    source_id: int
    # user_id is automatically set from authenticated user
    # title is optional, will be auto-generated if not provided


class ChatRead(ChatBase):
    id: int
    created_at: datetime
    updated_at: datetime
    user_id: int
    source_id: int
    source_name: Optional[str] = None
    user_email: Optional[str] = None


class ChatWithMessagesRead(ChatRead):
    messages: List[ChatMessageRead] = []


class ChatListRead(BaseModel):
    chats: List[ChatRead]
    total: int

    model_config = {
        "from_attributes": True
    }


# Schema for the enhanced ask endpoint that returns chat info
class AskRequest(BaseModel):
    question: str
    source_id: Optional[int] = None
    chat_id: Optional[int] = None


class AskResponse(BaseModel):
    answer: str
    contexts: List[dict]
    num_chunks_found: int
    filtered_by_source_id: int
    source_name: str
    chat_id: Optional[int] = None
    message_id: Optional[int] = None

    model_config = {
        "from_attributes": True
    }


# Alias for compatibility
ChatListResponse = ChatListRead
