"""
Routeurs de l'application.
"""

from .auth import router as auth_router
from .users import router as users_router
from .sources import router as sources_router
from .documents import router as documents_router
from .chat import router as chat_router
from .doc import router as doc_router
from .rag import router as rag_router
from .stats import router as stats_router
from .habilitations import router as habilitations_router
