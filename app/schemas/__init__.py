"""
Schémas Pydantic pour validation/IO.
"""

from .user import UserCreate, UserUpdate, UserRead, UserLogin, Token, TokenData, RefreshRequest, TokenPair
from .user_permission import UserPermission, UserPermissionCreate, UserPermissionUpdate, MenuItem, UserPermissionResponse
from .source import SourceCreate, SourceUpdate, SourceRead
from .document import DocumentCreate, DocumentUpdate, DocumentRead
from .chat import ChatCreate, ChatRead, ChatWithMessagesRead, ChatListRead, ChatMessageCreate, ChatMessageRead, AskRequest, AskResponse
from .habilitation import HabilitationCreate, HabilitationUpdate, HabilitationRead, HabilitationAttachSources, HabilitationAssignToUser
