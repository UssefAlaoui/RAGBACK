from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.document import Document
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
    doc = Document(
        title=payload.title,
        source_id=payload.source_id,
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
    # Plus de contrôle d'accès par groupe : tous les utilisateurs peuvent lire tous les documents
    return doc


@router.get("/by_source/{source_id}", response_model=List[DocumentRead])
def get_documents_by_source(
    source_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return db.query(Document).filter(Document.source_id == source_id).all()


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
    if payload.source_id is not None:
        doc.source_id = payload.source_id
    if payload.filename is not None:
        doc.filename = payload.filename
    if payload.mime_type is not None:
        doc.mime_type = payload.mime_type
    if payload.file_size is not None:
        doc.file_size = payload.file_size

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


# Liste de tous les documents (plus de notion de groupes)
@router.get("/my", response_model=List[DocumentRead])
def my_documents(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return db.query(Document).all()
