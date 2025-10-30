from typing import List, Dict, Any
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, selectinload

from app.database.database import get_db
from app.models.document import Document
from app.models.source import Source
from app.models.user import User
from app.schemas.source import SourceCreate, SourceUpdate, SourceRead
from app.core.security import get_current_user, require_roles

router = APIRouter()


def enrich_source_with_creator_updater(db: Session, source: Source) -> Dict[str, Any]:
    """Enrichit une source avec les emails du créateur et du modificateur"""
    source_dict = {
        "id": source.id,
        "name": source.name,
        "is_active": source.is_active,
        "credat": source.credat,
        "creusr": source.creusr,
        "upddat": source.upddat,
        "updusr": source.updusr,
        "creator_email": None,
        "updater_email": None,
        "documents": source.documents if hasattr(source, 'documents') else [],
    }
    
    if source.creusr:
        creator = db.query(User).filter(User.id == source.creusr).first()
        if creator:
            source_dict["creator_email"] = creator.email
    
    if source.updusr:
        updater = db.query(User).filter(User.id == source.updusr).first()
        if updater:
            source_dict["updater_email"] = updater.email
    
    return source_dict


@router.get("/", response_model=List[SourceRead])
def list_sources(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    # Admins see all sources; users see only sources linked to their habilitations
    if current_user.role == "admin":
        sources = db.query(Source).options(selectinload(Source.documents)).all()
    else:
        # Collect allowed source IDs via user's habilitations
        # user.habilitations is available via backref on association table
        allowed_ids = set()
        # Load user's habilitations with their sources efficiently if needed
        user = db.query(User).filter(User.id == current_user.id).first()
        for hab in getattr(user, "habilitations", []) or []:
            for src in getattr(hab, "sources", []) or []:
                allowed_ids.add(src.id)
        if not allowed_ids:
            sources = []
        else:
            sources = (
                db.query(Source)
                .options(selectinload(Source.documents))
                .filter(Source.id.in_(allowed_ids))
                .all()
            )
    return [enrich_source_with_creator_updater(db, source) for source in sources]


@router.post("/", response_model=SourceRead, status_code=status.HTTP_201_CREATED)
def create_source(
    payload: SourceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    existing = db.query(Source).filter(Source.name == payload.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="Source déjà existante")
    source = Source(
        name=payload.name,
        creusr=current_user.id,
    )
    db.add(source)
    db.commit()
    db.refresh(source)
    # Recharger avec les documents
    source = db.query(Source).options(selectinload(Source.documents)).filter(Source.id == source.id).first()
    return enrich_source_with_creator_updater(db, source)


@router.get("/{source_id}", response_model=SourceRead)
def get_source(source_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    source = db.query(Source).options(selectinload(Source.documents)).filter(Source.id == source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source non trouvée")
    return enrich_source_with_creator_updater(db, source)


@router.patch("/{source_id}", response_model=SourceRead)
def update_source(
    source_id: int,
    payload: SourceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    source = db.query(Source).options(selectinload(Source.documents)).filter(Source.id == source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source non trouvée")
    if payload.name is not None:
        source.name = payload.name
    if payload.is_active is not None:
        source.is_active = payload.is_active
    
    # Mettre à jour les champs de traçabilité
    source.updusr = current_user.id
    source.upddat = datetime.utcnow()
    
    db.add(source)
    db.commit()
    db.refresh(source)
    # Recharger avec les documents
    source = db.query(Source).options(selectinload(Source.documents)).filter(Source.id == source.id).first()
    return enrich_source_with_creator_updater(db, source)


@router.delete("/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_source(source_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles("admin"))):
    source = db.query(Source).filter(Source.id == source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source non trouvée")
    db.delete(source)
    db.commit()
    return None
