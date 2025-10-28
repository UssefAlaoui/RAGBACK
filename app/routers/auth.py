from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.user import User
from app.schemas.user import UserCreate, UserRead, UserLogin, Token, RefreshRequest, TokenPair
from app.core.security import (
    get_password_hash,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    require_roles,
)
from app.core.config import settings

router = APIRouter()

@router.post("/login", response_model=TokenPair)
def login(payload: UserLogin, db: Session = Depends(get_db)) -> TokenPair:
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Identifiants invalides")

    # Vérifier si l'utilisateur est actif
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Votre compte a été désactivé. Veuillez contacter un administrateur pour le réactiver.")

    # Mettre à jour la date de dernière connexion
    from datetime import datetime
    user.last_login = datetime.utcnow()
    db.commit()

    access = create_access_token(subject=user.email, extra={"role": user.role})
    refresh = create_refresh_token(subject=user.email)
    return TokenPair(
        access_token=access,
        refresh_token=refresh,
        token_type="bearer",
        expires_in=int(settings.ACCESS_TOKEN_EXPIRE_MINUTES) * 60,
        refresh_expires_in=int(settings.REFRESH_TOKEN_EXPIRE_MINUTES) * 60,
    )


@router.post("/refresh", response_model=TokenPair)
def refresh_token(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenPair:
    # Valide le refresh token et génère un nouveau couple
    email = decode_refresh_token(payload.refresh_token)
    user = db.query(User).filter(User.email == email).first()
    if not user:
        # L'utilisateur a peut-être été supprimé depuis
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token invalide")

    # Vérifier si l'utilisateur est toujours actif
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Votre compte a été désactivé. Veuillez contacter un administrateur pour le réactiver.")

    new_access = create_access_token(subject=email)
    # Rotation du refresh token (bonne pratique)
    new_refresh = create_refresh_token(subject=email)
    return TokenPair(
        access_token=new_access,
        refresh_token=new_refresh,
        token_type="bearer",
        expires_in=int(settings.ACCESS_TOKEN_EXPIRE_MINUTES) * 60,
        refresh_expires_in=int(settings.REFRESH_TOKEN_EXPIRE_MINUTES) * 60,
    )


@router.post("/register", response_model=TokenPair)
def register(payload: UserCreate, db: Session = Depends(get_db)) -> TokenPair:
    # Vérifier si l'utilisateur existe déjà
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email déjà enregistré")

    # Créer le nouvel utilisateur
    user = User(
        email=payload.email,
        hashed_password=get_password_hash(payload.password),
        is_active=True,
        role=payload.role if payload.role else "user",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # Générer les tokens
    access = create_access_token(subject=user.email, extra={"role": user.role})
    refresh = create_refresh_token(subject=user.email)
    return TokenPair(
        access_token=access,
        refresh_token=refresh,
        token_type="bearer",
        expires_in=int(settings.ACCESS_TOKEN_EXPIRE_MINUTES) * 60,
        refresh_expires_in=int(settings.REFRESH_TOKEN_EXPIRE_MINUTES) * 60,
    )
