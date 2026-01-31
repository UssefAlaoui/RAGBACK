from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.user import User
from app.models.user_permission import UserPermission
from app.schemas.user_permission import UserPermission as UserPermissionSchema, UserPermissionCreate, UserPermissionUpdate, MenuItem
from app.core.security import get_current_user

router = APIRouter()


@router.get("/menu-items", response_model=List[MenuItem])
async def get_available_menu_items():
    """Retourne la liste des menus disponibles"""
    return [
        {"key": "dashboard", "label": "Dashboard", "path": "/dashboard", "icon": "LayoutDashboard"},
        {"key": "users", "label": "Utilisateurs", "path": "/users", "icon": "Users"},
        {"key": "sources", "label": "Sources", "path": "/sources", "icon": "Database"},
        {"key": "knowledge-base", "label": "Base de connaissance", "path": "/knowledge-base", "icon": "BookOpen"},
        {"key": "habilitations", "label": "Groupes", "path": "/habilitations", "icon": "Shield"},
        {"key": "chat", "label": "Chat", "path": "/chat", "icon": "MessageSquare"},
    ]


@router.get("/users/{user_id}/permissions", response_model=List[UserPermissionSchema])
async def get_user_permissions(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Récupère les permissions d'un utilisateur spécifique"""
    # Vérifier que l'utilisateur existe
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur non trouvé"
        )
    
    permissions = db.query(UserPermission).filter(UserPermission.user_id == user_id).all()
    return permissions


@router.post("/users/{user_id}/permissions", response_model=UserPermissionSchema)
async def create_user_permission(
    user_id: int,
    permission_data: UserPermissionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Crée une nouvelle permission pour un utilisateur"""
    # Vérifier que l'utilisateur existe
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur non trouvé"
        )
    
    # Vérifier que la permission n'existe pas déjà
    existing_permission = db.query(UserPermission).filter(
        UserPermission.user_id == user_id,
        UserPermission.menu_item == permission_data.menu_item
    ).first()
    
    if existing_permission:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cette permission existe déjà pour cet utilisateur"
        )
    
    # Créer la permission
    permission = UserPermission(
        user_id=user_id,
        menu_item=permission_data.menu_item,
        can_access=permission_data.can_access,
        creusr=current_user.id
    )
    
    db.add(permission)
    db.commit()
    db.refresh(permission)
    
    return permission


@router.patch("/users/{user_id}/permissions/{menu_item}", response_model=UserPermissionSchema)
async def update_user_permission(
    user_id: int,
    menu_item: str,
    permission_data: UserPermissionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Met à jour une permission utilisateur"""
    # Vérifier que l'utilisateur existe
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur non trouvé"
        )
    
    # Récupérer la permission existante
    permission = db.query(UserPermission).filter(
        UserPermission.user_id == user_id,
        UserPermission.menu_item == menu_item
    ).first()
    
    if not permission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Permission non trouvée"
        )
    
    # Mettre à jour la permission
    permission.can_access = permission_data.can_access
    permission.updusr = current_user.id
    
    db.commit()
    db.refresh(permission)
    
    return permission


@router.delete("/users/{user_id}/permissions/{menu_item}")
async def delete_user_permission(
    user_id: int,
    menu_item: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Supprime une permission utilisateur"""
    # Vérifier que l'utilisateur existe
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur non trouvé"
        )
    
    # Récupérer la permission existante
    permission = db.query(UserPermission).filter(
        UserPermission.user_id == user_id,
        UserPermission.menu_item == menu_item
    ).first()
    
    if not permission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Permission non trouvée"
        )
    
    db.delete(permission)
    db.commit()
    
    return {"detail": "Permission supprimée avec succès"}


@router.post("/users/{user_id}/permissions/batch")
async def batch_update_user_permissions(
    user_id: int,
    permissions_data: List[UserPermissionCreate],
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Met à jour les permissions en lot pour un utilisateur"""
    # Vérifier que l'utilisateur existe
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur non trouvé"
        )
    
    # Supprimer les permissions existantes
    db.query(UserPermission).filter(UserPermission.user_id == user_id).delete()
    
    # Créer les nouvelles permissions
    new_permissions = []
    for perm_data in permissions_data:
        permission = UserPermission(
            user_id=user_id,
            menu_item=perm_data.menu_item,
            can_access=perm_data.can_access,
            creusr=current_user.id
        )
        db.add(permission)
        new_permissions.append(permission)
    
    db.commit()
    
    # Rafraîchir les permissions pour les retourner
    for permission in new_permissions:
        db.refresh(permission)
    
    return {"detail": f"{len(new_permissions)} permissions mises à jour avec succès"}
