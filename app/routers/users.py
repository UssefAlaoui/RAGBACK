from typing import List, Dict, Any
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.user import User
from app.models.user_permission import UserPermission
from app.schemas.user import UserCreate, UserUpdate, UserRead
from app.schemas.user_permission import UserPermission as UserPermissionSchema, UserPermissionCreate, UserPermissionUpdate
from app.core.security import get_password_hash
from app.core.security import get_current_user, require_roles

router = APIRouter()


def enrich_user_with_creator_updater(db: Session, user: User) -> Dict[str, Any]:
    """Enrichit un user avec les emails du créateur et du modificateur"""
    user_dict = {
        "id": user.id,
        "email": user.email,
        "is_active": user.is_active,
        "role": user.role,
        "credat": user.credat,
        "creusr": user.creusr,
        "upddat": user.upddat,
        "updusr": user.updusr,
        "creator_email": None,
        "updater_email": None,
    }
    
    if user.creusr:
        creator = db.query(User).filter(User.id == user.creusr).first()
        if creator:
            user_dict["creator_email"] = creator.email
    
    if user.updusr:
        updater = db.query(User).filter(User.id == user.updusr).first()
        if updater:
            user_dict["updater_email"] = updater.email
    
    return user_dict


@router.get("/", response_model=List[UserRead])
def list_users(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),  # réservé aux admins
):
    users = db.query(User).all()
    return [enrich_user_with_creator_updater(db, user) for user in users]


@router.get("/me", response_model=UserRead)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return enrich_user_with_creator_updater(db, current_user)


@router.get("/{user_id:int}", response_model=UserRead)
def get_user(user_id: int, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Utilisateur non trouvé")
    return enrich_user_with_creator_updater(db, user)


@router.post("/", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),  # réservé aux admins
):
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email déjà enregistré")
    user = User(
        email=payload.email,
        hashed_password=get_password_hash(payload.password),
        is_active=True,
        role=payload.role if payload.role else "user",
        creusr=current_user.id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return enrich_user_with_creator_updater(db, user)


@router.patch("/{user_id:int}", response_model=UserRead)
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Utilisateur non trouvé")

    if payload.email is not None:
        user.email = payload.email
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.password is not None:
        user.hashed_password = get_password_hash(payload.password)
    # La modification du rôle n'est autorisée que pour un admin
    if payload.role is not None:
        if current_user.role != "admin":
            raise HTTPException(status_code=403, detail="Seul un admin peut modifier les rôles")
        user.role = payload.role

    # Mettre à jour les champs de traçabilité
    user.updusr = current_user.id
    user.upddat = datetime.utcnow()

    db.add(user)
    db.commit()
    db.refresh(user)
    return enrich_user_with_creator_updater(db, user)


@router.delete("/{user_id:int}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),  # réservé aux admins
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Utilisateur non trouvé")
    db.delete(user)
    db.commit()
    return None


# Routes pour les permissions utilisateur
@router.get("/{user_id}/permissions", response_model=List[UserPermissionSchema])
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


@router.post("/{user_id}/permissions", response_model=UserPermissionSchema)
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


@router.patch("/{user_id}/permissions/{menu_item}", response_model=UserPermissionSchema)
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


@router.delete("/{user_id}/permissions/{menu_item}")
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
