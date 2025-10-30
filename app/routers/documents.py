from typing import List, Dict, Any
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.document import Document
from app.models.user import User
from app.schemas.document import DocumentCreate, DocumentUpdate, DocumentRead
from app.core.security import get_current_user, require_roles

router = APIRouter()


def enrich_document_with_creator_updater(db: Session, doc: Document) -> Dict[str, Any]:
    """Enrichit un document avec les emails du créateur et du modificateur"""
    doc_dict = {
        "id": doc.id,
        "title": doc.title,
        "source_id": doc.source_id,
        "credat": doc.credat,
        "creusr": doc.creusr,
        "upddat": doc.upddat,
        "updusr": doc.updusr,
        "uploaded_by": doc.uploaded_by,
        "filename": doc.filename,
        "mime_type": doc.mime_type,
        "file_size": doc.file_size,
        "creator_email": None,
        "updater_email": None,
    }
    
    if doc.creusr:
        creator = db.query(User).filter(User.id == doc.creusr).first()
        if creator:
            doc_dict["creator_email"] = creator.email
    
    if doc.updusr:
        updater = db.query(User).filter(User.id == doc.updusr).first()
        if updater:
            doc_dict["updater_email"] = updater.email
    
    return doc_dict


# Admin: gérer tous les documents
@router.get("/", response_model=List[DocumentRead])
def list_documents(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    documents = db.query(Document).all()
    return [enrich_document_with_creator_updater(db, doc) for doc in documents]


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
        creusr=current_user.id,
        filename=payload.filename,
        mime_type=payload.mime_type,
        file_size=payload.file_size,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return enrich_document_with_creator_updater(db, doc)


@router.get("/{doc_id:int}", response_model=DocumentRead)
def get_document(doc_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document non trouvé")
    # Plus de contrôle d'accès par groupe : tous les utilisateurs peuvent lire tous les documents
    return enrich_document_with_creator_updater(db, doc)


@router.get("/by_source/{source_id}", response_model=List[DocumentRead])
def get_documents_by_source(
    source_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    documents = db.query(Document).filter(Document.source_id == source_id).all()
    return [enrich_document_with_creator_updater(db, doc) for doc in documents]


@router.patch("/{doc_id}", response_model=DocumentRead)
def update_document(
    doc_id: int,
    payload: DocumentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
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

    # Mettre à jour les champs de traçabilité
    doc.updusr = current_user.id
    doc.upddat = datetime.utcnow()

    db.add(doc)
    db.commit()
    db.refresh(doc)
    return enrich_document_with_creator_updater(db, doc)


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
    documents = db.query(Document).all()
    return [enrich_document_with_creator_updater(db, doc) for doc in documents]
