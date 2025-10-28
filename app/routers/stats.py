from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, and_, or_
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.user import User
from app.models.document import Document
from app.models.source import Source
from app.core.security import get_current_user, require_roles
from pydantic import BaseModel
from typing import List, Optional, Dict, Any, Union

router = APIRouter()

class DashboardStats(BaseModel):
    total_users: int
    active_users_this_month: int
    total_sources: int
    active_sources: int
    documents_this_month: int
    total_documents: int
    storage_used_this_month: int
    total_storage_used: int
    active_users_count: int  # Utilisateurs connectés ce mois-ci
    new_users_this_month: int  # Nouveaux utilisateurs ce mois-ci

@router.get("/dashboard", response_model=DashboardStats)
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin"))
):
    # Dates importantes
    now = datetime.utcnow()
    one_month_ago = now - timedelta(days=30)
    
    # 1. Nombre total d'utilisateurs
    total_users = db.query(User).count()
    
    # 2. Nouveaux utilisateurs ce mois-ci
    new_users_this_month = db.query(User).filter(
        User.created_at >= one_month_ago
    ).count()
    
    # 3. Utilisateurs actifs ce mois-ci (ayant une date de dernière connexion)
    active_users_this_month = db.query(User).filter(
        User.last_login.isnot(None),
        User.last_login >= one_month_ago
    ).count()
    
    # 4. Nombre d'utilisateurs actuellement connectés (au cours du dernier jour)
    active_users_count = db.query(User).filter(
        User.last_login.isnot(None),
        User.last_login >= (now - timedelta(hours=24))
    ).count()
    
    # 5. Nombre total de sources
    total_sources = db.query(Source).count()
    
    # 6. Sources actives (is_active = True)
    active_sources = db.query(Source).filter(Source.is_active == True).count()
    
    # 7. Documents ajoutés ce mois-ci
    documents_this_month = db.query(Document).filter(
        Document.created_at >= one_month_ago
    ).count()
    
    # 8. Nombre total de documents
    total_documents = db.query(Document).count()
    
    # 9. Stockage utilisé ce mois-ci (en octets)
    storage_used_this_month = db.query(
        func.coalesce(func.sum(Document.file_size), 0)
    ).filter(
        Document.created_at >= one_month_ago
    ).scalar() or 0
    
    # 10. Stockage total utilisé (en octets)
    total_storage_used = db.query(
        func.coalesce(func.sum(Document.file_size), 0)
    ).scalar() or 0
    
    return {
        "total_users": total_users,
        "new_users_this_month": new_users_this_month,
        "active_users_this_month": active_users_this_month,
        "active_users_count": active_users_count,
        "total_sources": total_sources,
        "active_sources": active_sources,
        "documents_this_month": documents_this_month,
        "total_documents": total_documents,
        "storage_used_this_month": storage_used_this_month,
        "total_storage_used": total_storage_used
    }
