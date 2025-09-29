"""
Services métier liés aux utilisateurs.
(Séparer la logique métier des routeurs facilite les tests et la maintenance.)
"""
from sqlalchemy.orm import Session
from typing import List, Optional

from app.models.user import User
from app.core.security import get_password_hash


def list_users(db: Session) -> List[User]:
    return db.query(User).all()


def get_user(db: Session, user_id: int) -> Optional[User]:
    return db.query(User).filter(User.id == user_id).first()


def create_user(db: Session, email: str, password: str) -> User:
    user = User(email=email, hashed_password=get_password_hash(password), is_active=True)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_user(db: Session, user: User, *, email: str | None = None, password: str | None = None, is_active: bool | None = None) -> User:
    if email is not None:
        user.email = email
    if is_active is not None:
        user.is_active = is_active
    if password is not None:
        user.hashed_password = get_password_hash(password)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def delete_user(db: Session, user: User) -> None:
    db.delete(user)
    db.commit()
