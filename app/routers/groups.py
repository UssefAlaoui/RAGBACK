from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.group import Group
from app.models.user import User
from app.schemas.group import GroupCreate, GroupUpdate, GroupRead
from app.core.security import get_current_user, require_roles

router = APIRouter()


@router.get("/", response_model=List[GroupRead])
def list_groups(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),  # admin only
):
    return db.query(Group).all()


@router.post("/", response_model=GroupRead, status_code=status.HTTP_201_CREATED)
def create_group(
    payload: GroupCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),  # admin only
):
    existing = db.query(Group).filter(Group.name == payload.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="Nom de groupe déjà utilisé")
    group = Group(name=payload.name, description=payload.description)
    db.add(group)
    db.commit()
    db.refresh(group)
    return group


@router.get("/{group_id:int}", response_model=GroupRead)
def get_group(
    group_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),  # admin only
):
    group = db.query(Group).filter(Group.id == group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail="Groupe non trouvé")
    return group


@router.patch("/{group_id:int}", response_model=GroupRead)
def update_group(
    group_id: int,
    payload: GroupUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),  # admin only
):
    group = db.query(Group).filter(Group.id == group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail="Groupe non trouvé")

    if payload.name is not None:
        # Assurer l'unicité du nom si changé
        other = db.query(Group).filter(Group.name == payload.name, Group.id != group_id).first()
        if other:
            raise HTTPException(status_code=400, detail="Nom de groupe déjà utilisé")
        group.name = payload.name
    if payload.description is not None:
        group.description = payload.description

    db.add(group)
    db.commit()
    db.refresh(group)
    return group


@router.delete("/{group_id:int}", status_code=status.HTTP_204_NO_CONTENT)
def delete_group(
    group_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),  # admin only
):
    group = db.query(Group).filter(Group.id == group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail="Groupe non trouvé")
    db.delete(group)
    db.commit()
    return None


# Gestion des membres d'un groupe (admin only)
@router.post("/{group_id:int}/members/{user_id:int}", status_code=status.HTTP_204_NO_CONTENT)
def add_member(
    group_id: int,
    user_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),  # admin only
):
    group = db.query(Group).filter(Group.id == group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail="Groupe non trouvé")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Utilisateur non trouvé")

    if user not in group.users:
        group.users.append(user)
        db.add(group)
        db.commit()
    return None


@router.delete("/{group_id:int}/members/{user_id:int}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(
    group_id: int,
    user_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),  # admin only
):
    group = db.query(Group).filter(Group.id == group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail="Groupe non trouvé")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Utilisateur non trouvé")

    if user in group.users:
        group.users.remove(user)
        db.add(group)
        db.commit()
    return None


# Récupérer les groupes de l'utilisateur courant
@router.get("/my", response_model=List[GroupRead])
def my_groups(current_user: User = Depends(get_current_user)):
    return current_user.groups
