from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, selectinload

from app.database.database import get_db
from app.models.document import Document
from app.models.source import Source
from app.models.user import User
from app.schemas.source import SourceCreate, SourceUpdate, SourceRead
from app.core.security import get_current_user, require_roles

router = APIRouter()


@router.get("/", response_model=List[SourceRead])
def list_sources(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return db.query(Source).options(selectinload(Source.documents)).all()


@router.post("/", response_model=SourceRead, status_code=status.HTTP_201_CREATED)
def create_source(
    payload: SourceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    existing = db.query(Source).filter(Source.name == payload.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="Source déjà existante")
    source = Source(name=payload.name)
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


@router.get("/{source_id}", response_model=SourceRead)
def get_source(source_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    source = db.query(Source).options(selectinload(Source.documents)).filter(Source.id == source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source non trouvée")
    return source


@router.patch("/{source_id}", response_model=SourceRead)
def update_source(
    source_id: int,
    payload: SourceUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    source = db.query(Source).options(selectinload(Source.documents)).filter(Source.id == source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source non trouvée")
    if payload.name is not None:
        source.name = payload.name
    if payload.is_active is not None:
        source.is_active = payload.is_active
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


@router.delete("/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_source(source_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles("admin"))):
    source = db.query(Source).filter(Source.id == source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source non trouvée")
    db.delete(source)
    db.commit()
    return None
