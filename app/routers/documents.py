from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.document import Document
from app.models.group import Group
from app.models.user import User
from app.schemas.document import DocumentCreate, DocumentUpdate, DocumentRead
from app.core.security import get_current_user, require_roles

router = APIRouter()


# Admin: gérer tous les documents
@router.get("/", response_model=List[DocumentRead])
def list_documents(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    return db.query(Document).all()


@router.post("/", response_model=DocumentRead, status_code=status.HTTP_201_CREATED)
def create_document(
    payload: DocumentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    group = db.query(Group).filter(Group.id == payload.group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail="Groupe non trouvé")

    doc = Document(
        title=payload.title,
        group_id=payload.group_id,
        uploaded_by=current_user.id,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


@router.get("/{doc_id:int}", response_model=DocumentRead)
def get_document(doc_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document non trouvé")
    # Contrôle d'accès: un utilisateur ne peut lire que les docs des groupes dont il est membre
    if current_user.role != "admin" and all(g.id != doc.group_id for g in current_user.groups):
        raise HTTPException(status_code=403, detail="Accès refusé au document")
    return doc


@router.get("/group/{group_id}", response_model=List[DocumentRead])
def get_documents_by_group(
    group_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    group = db.query(Group).filter(Group.id == group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail="Groupe non trouvé")

    # Admin a accès à tout; sinon l'utilisateur doit être membre du groupe
    if current_user.role != "admin" and all(g.id != group_id for g in current_user.groups):
        raise HTTPException(status_code=403, detail="Accès refusé à ce groupe")

    return db.query(Document).filter(Document.group_id == group_id).all()


@router.patch("/{doc_id}", response_model=DocumentRead)
def update_document(
    doc_id: int,
    payload: DocumentUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document non trouvé")

    if payload.title is not None:
        doc.title = payload.title
    if payload.group_id is not None:
        group = db.query(Group).filter(Group.id == payload.group_id).first()
        if not group:
            raise HTTPException(status_code=404, detail="Groupe non trouvé")
        doc.group_id = payload.group_id

    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(doc_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles("admin"))):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document non trouvé")
    db.delete(doc)
    db.commit()
    return None


# Liste des documents accessibles par l'utilisateur courant (par groupe)
@router.get("/my", response_model=List[DocumentRead])
def my_documents(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if current_user.role == "admin":
        return db.query(Document).all()
    group_ids = [g.id for g in current_user.groups]
    return db.query(Document).filter(Document.group_id.in_(group_ids)).all()
