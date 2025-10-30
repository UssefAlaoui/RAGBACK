from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.habilitation import Habilitation, habilitation_sources, user_habilitations
from app.models.source import Source
from app.models.user import User
from app.schemas.habilitation import (
    HabilitationCreate,
    HabilitationUpdate,
    HabilitationRead,
    HabilitationAttachSources,
    HabilitationAssignToUser,
)
from app.core.security import get_current_user, require_roles

router = APIRouter(prefix="/habilitations", tags=["Habilitations"])


@router.get("/", response_model=List[HabilitationRead])
def list_habilitations(db: Session = Depends(get_db), _: User = Depends(require_roles("admin"))):
    habs = db.query(Habilitation).all()
    result: List[HabilitationRead] = []
    for h in habs:
        result.append(HabilitationRead(
            id=h.id,
            name=h.name,
            description=h.description,
            user_ids=[u.id for u in getattr(h, 'users', []) or []],
            source_ids=[s.id for s in getattr(h, 'sources', []) or []],
        ))
    return result


@router.post("/", response_model=HabilitationRead, status_code=status.HTTP_201_CREATED)
def create_habilitation(payload: HabilitationCreate, db: Session = Depends(get_db), _: User = Depends(require_roles("admin"))):
    exists = db.query(Habilitation).filter(Habilitation.name == payload.name).first()
    if exists:
        raise HTTPException(status_code=400, detail="Habilitation déjà existante")
    hab = Habilitation(name=payload.name, description=payload.description)
    db.add(hab)
    db.commit()
    db.refresh(hab)
    return hab


@router.patch("/{habilitation_id}", response_model=HabilitationRead)
def update_habilitation(habilitation_id: int, payload: HabilitationUpdate, db: Session = Depends(get_db), _: User = Depends(require_roles("admin"))):
    hab = db.query(Habilitation).filter(Habilitation.id == habilitation_id).first()
    if not hab:
        raise HTTPException(status_code=404, detail="Habilitation non trouvée")
    if payload.name is not None:
        hab.name = payload.name
    if payload.description is not None:
        hab.description = payload.description
    db.add(hab)
    db.commit()
    db.refresh(hab)
    return hab


@router.delete("/{habilitation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_habilitation(habilitation_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles("admin"))):
    hab = db.query(Habilitation).filter(Habilitation.id == habilitation_id).first()
    if not hab:
        raise HTTPException(status_code=404, detail="Habilitation non trouvée")
    db.delete(hab)
    db.commit()
    return None


@router.post("/{habilitation_id}/sources", status_code=status.HTTP_204_NO_CONTENT)
def attach_sources(habilitation_id: int, payload: HabilitationAttachSources, db: Session = Depends(get_db), _: User = Depends(require_roles("admin"))):
    hab = db.query(Habilitation).filter(Habilitation.id == habilitation_id).first()
    if not hab:
        raise HTTPException(status_code=404, detail="Habilitation non trouvée")
    # Validate sources
    sources = db.query(Source).filter(Source.id.in_(payload.source_ids)).all()
    found_ids = {s.id for s in sources}
    missing = set(payload.source_ids) - found_ids
    if missing:
        raise HTTPException(status_code=400, detail=f"Sources inexistantes: {sorted(list(missing))}")

    # Replace full set of associations with provided list (synchronization)
    new_ids = set(payload.source_ids)
    current_ids = {s.id for s in hab.sources}

    # Remove unselected
    hab.sources = [s for s in hab.sources if s.id in new_ids]

    # Add missing
    for sid in new_ids - current_ids:
        src = next((s for s in sources if s.id == sid), None)
        if src:
            hab.sources.append(src)

    db.add(hab)
    db.commit()
    return None


@router.delete("/{habilitation_id}/sources/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def detach_source(habilitation_id: int, source_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles("admin"))):
    hab = db.query(Habilitation).filter(Habilitation.id == habilitation_id).first()
    if not hab:
        raise HTTPException(status_code=404, detail="Habilitation non trouvée")
    hab.sources = [s for s in hab.sources if s.id != source_id]
    db.add(hab)
    db.commit()
    return None


@router.post("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def assign_habilitations_to_user(user_id: int, payload: HabilitationAssignToUser, db: Session = Depends(get_db), _: User = Depends(require_roles("admin"))):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Utilisateur non trouvé")
    # Validate habilitations
    habs = db.query(Habilitation).filter(Habilitation.id.in_(payload.habilitation_ids)).all()
    found_ids = {h.id for h in habs}
    missing = set(payload.habilitation_ids) - found_ids
    if missing:
        raise HTTPException(status_code=400, detail=f"Habilitations inexistantes: {sorted(list(missing))}")
    existing_ids = {h.id for h in user.habilitations}
    for hid in payload.habilitation_ids:
        if hid not in existing_ids:
            h = next(h for h in habs if h.id == hid)
            user.habilitations.append(h)
    db.add(user)
    db.commit()
    return None


@router.delete("/users/{user_id}/{habilitation_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_habilitation_from_user(user_id: int, habilitation_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles("admin"))):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Utilisateur non trouvé")
    user.habilitations = [h for h in user.habilitations if h.id != habilitation_id]
    db.add(user)
    db.commit()
    return None


@router.get("/users/{user_id}", response_model=List[HabilitationRead])
def get_habilitations_for_user(user_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Utilisateur non trouvé")
    result: List[HabilitationRead] = []
    for h in user.habilitations:
        result.append(HabilitationRead(
            id=h.id,
            name=h.name,
            description=h.description,
            user_ids=[u.id for u in getattr(h, 'users', []) or []],
            source_ids=[s.id for s in getattr(h, 'sources', []) or []],
        ))
    return result
