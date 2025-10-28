import os
import io
import json
import hashlib
import uuid
import traceback
import tempfile
from typing import List
from pathlib import Path
from datetime import datetime

from app.schemas.chat import AskResponse

import fitz  # PyMuPDF
from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from openai import OpenAI
from pgvector.sqlalchemy import Vector

from app.core.config import settings
from app.core.security import get_current_user
from app.database.database import get_db
from app.models.user import User
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.source import Source
from app.models.chat import Chat
from app.models.chat_message import ChatMessage

router = APIRouter()


# Supprimé : l'endpoint /sources/ est maintenant dans sources_router


# === Text extraction ===
def extract_text(file_path: str) -> str:
    doc = fitz.open(file_path)
    try:
        texts: List[str] = []
        for page in doc:
            texts.append(page.get_text("text"))
        return "\n".join(texts)
    finally:
        doc.close()


# === Text chunking ===
def chunk_text(text: str, max_length: int = 120, overlap: int = 25) -> List[str]:
    words = text.split()
    chunks: List[str] = []
    i = 0
    while i < len(words):
        chunk = words[i : i + max_length]
        if chunk:
            chunks.append(" ".join(chunk))
        step = max_length - overlap
        if step <= 0:
            # Avoid infinite loop if bad params
            break
        i += step
    return chunks


# === Embeddings (OpenAI) ===
_client = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=settings.OPENAI_API_KEY)
    return _client


def get_embedding(text: str) -> List[float]:
    if not settings.OPENAI_API_KEY and not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY manquant dans l'environnement")
    # Truncate overly long text to avoid token limits
    text = text[:8000]
    client = _get_client()
    emb = client.embeddings.create(
        model=settings.OPENAI_EMBEDDING_MODEL,
        input=text,
    )
    return emb.data[0].embedding  # type: ignore[return-value]


# === Upload Multiple Files Endpoint ===
@router.post("/upload-files/")
async def upload_files(
    files: list[UploadFile] = File(...),
    source_id: int = Form(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        created = 0
        created_documents: list[dict] = []

        # Validate source existence
        source = db.query(Source).filter(Source.id == source_id).first()
        if not source:
            raise HTTPException(status_code=404, detail="Source non trouvée")

        for file in files:
            # Cross-platform: fonctionne sur Windows et Linux
            temp_dir = tempfile.gettempdir()
            
            # Sécurité: nettoyer le nom de fichier pour éviter les injections de chemin
            safe_filename = os.path.basename(file.filename or "document.pdf")
            temp_filename = f"{uuid.uuid4()}_{safe_filename}"
            temp_path = os.path.join(temp_dir, temp_filename)
            
            # Sauvegarder le fichier temporairement
            with open(temp_path, "wb") as f:
                content = await file.read()
                f.write(content)

            try:
                # Créer l'entrée Document avec métadonnées
                doc = Document(
                    title=safe_filename,
                    source_id=source_id,
                    uploaded_by=current_user.id,
                    filename=safe_filename,
                    mime_type=file.content_type if hasattr(file, "content_type") else None,
                    file_size=len(content) if content is not None else None,
                )
                db.add(doc)
                db.commit()
                db.refresh(doc)
                created_documents.append({
                    "id": doc.id,
                    "title": doc.title,
                    "source_id": doc.source_id,
                    "source_name": source.name,
                    "filename": doc.filename,
                })

                # Extraire le texte du PDF
                text = extract_text(temp_path)
                
                # Découper en chunks
                chunks = chunk_text(text)
                
                for ch in chunks:
                    doc_hash = hashlib.sha256(ch.encode("utf-8")).hexdigest()
                    
                    # Vérifier si le chunk existe déjà
                    exists = (
                        db.query(DocumentChunk)
                        .filter(
                            DocumentChunk.doc_hash == doc_hash,
                            DocumentChunk.document_id == doc.id,
                        )
                        .first()
                    )
                    if exists:
                        continue
                    
                    # Générer l'embedding
                    embedding = get_embedding(ch)
                    
                    # Créer l'entrée en base
                    row = DocumentChunk(
                        doc_hash=doc_hash,
                        content=ch,
                        meta={
                            "filename": file.filename,
                            "uploaded_by": getattr(current_user, "email", None),
                        },
                        embedding=embedding,
                        document_id=doc.id,
                    )
                    db.add(row)
                    created += 1
                
                db.commit()
                
            finally:
                # Nettoyer le fichier temporaire
                try:
                    if os.path.exists(temp_path):
                        os.remove(temp_path)
                except OSError as e:
                    print(f"Erreur lors de la suppression du fichier temporaire: {e}")

        return {
            "status": "success",
            "inserted_chunks": created,
            "documents_created": created_documents,
            "message": f"{created} chunks insérés avec succès"
        }
        
    except Exception as e:
        db.rollback()
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors du traitement des fichiers: {str(e)}"
        )

# === Ask a Question Endpoint ===
@router.post("/ask/", response_model=AskResponse)
async def ask_question(
    question: str = Form(...),
    source_id: int = Form(...),  # Filtrage par id de source
    chat_id: int = Form(None),  # ID de conversation existante (optionnel)
    top_k: int = Form(3),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        if top_k <= 0 or top_k > 50:
            top_k = 3

        # Vérifier l'existence de la source
        source = db.query(Source).filter(Source.id == source_id).first()
        if not source:
            return JSONResponse({
                "answer": f"Aucune source trouvée pour l'id {source_id}",
                "contexts": [],
                "num_chunks_found": 0,
                "filtered_by_source_id": source_id,
                "source_name": "",
                "chat_id": None,
                "message_id": None
            })

        # Gestion de la conversation
        chat = None
        if chat_id:
            # Vérifier que la conversation existe et appartient à l'utilisateur
            chat = db.query(Chat).filter(
                Chat.id == chat_id,
                Chat.user_id == current_user.id,
                Chat.source_id == source_id
            ).first()
            if not chat:
                return JSONResponse({
                    "answer": f"Conversation {chat_id} non trouvée ou accès non autorisé",
                    "contexts": [],
                    "num_chunks_found": 0,
                    "filtered_by_source_id": source_id,
                    "source_name": source.name,
                    "chat_id": None,
                    "message_id": None
                })
        else:
            # Créer une nouvelle conversation
            chat_title = f"Chat avec {source.name} - {question[:50]}..."
            chat = Chat(
                title=chat_title,
                user_id=current_user.id,
                source_id=source_id
            )
            db.add(chat)
            db.commit()
            db.refresh(chat)

        # Sauvegarder la question comme message
        question_message = ChatMessage(
            content=question,
            message_type="question",
            chat_id=chat.id,
            user_id=current_user.id
        )
        db.add(question_message)
        db.commit()
        db.refresh(question_message)

        # Générer l'embedding de la question
        q_emb = get_embedding(question)

        # Recherche de similarité dans les documents de cette source
        results: List[DocumentChunk] = (
            db.query(DocumentChunk)
            .join(Document)
            .filter(Document.source_id == source_id)
            .order_by(DocumentChunk.embedding.l2_distance(q_emb))
            .limit(top_k)
            .all()
        )

        if not results:
            return JSONResponse({
                "answer": f"Aucun chunk trouvé pour la source id {source_id}.",
                "contexts": [],
                "num_chunks_found": 0,
                "filtered_by_source_id": source_id,
                "source_name": source.name,
                "chat_id": chat.id,
                "message_id": question_message.id
            })

        # Construire le contexte
        context_text = "\n\n".join([r.content for r in results])

        # Préparer les messages pour OpenAI
        messages = [
            {
                "role": "system",
                "content": "Tu es un assistant utile. Réponds en français en te basant uniquement sur le contexte fourni."
            },
            {
                "role": "user",
                "content": (
                    "Utilise le contexte suivant pour répondre à la question.\n\n"
                    f"CONTEXTE:\n{context_text}\n\n"
                    f"QUESTION: {question}\n\n"
                    "Si l'information n'est pas dans le contexte, dis-le clairement."
                ),
            },
        ]

        # Appel à OpenAI
        client = _get_client()
        chat_completion = client.chat.completions.create(
            model=settings.OPENAI_CHAT_MODEL,
            messages=messages,
            temperature=0.2,
        )

        answer = chat_completion.choices[0].message.content if chat_completion.choices else ""

        # Préparer les métadonnées de la réponse
        metadata = {
            "contexts_used": len(results),
            "source_id": source_id,
            "source_name": source.name,
            "top_k": top_k,
            "model": settings.OPENAI_CHAT_MODEL,
            "chunks": [
                {
                    "content": r.content[:200] + "..." if len(r.content) > 200 else r.content,
                    "document_id": r.document_id,
                    "filename": (r.meta or {}).get("filename"),
                }
                for r in results
            ]
        }

        # Sauvegarder la réponse comme message
        answer_message = ChatMessage(
            content=answer,
            message_type="answer",
            chat_id=chat.id,
            user_id=current_user.id,  # La réponse est aussi liée à l'utilisateur
            message_metadata=json.dumps(metadata)
        )
        db.add(answer_message)

        # Mettre à jour la date de modification de la conversation
        chat.updated_at = datetime.utcnow()

        db.commit()

        # Préparer les contextes avec des infos document
        contexts = []
        for r in results:
            context_info = {
                "content": r.content[:200] + "..." if len(r.content) > 200 else r.content,
                "document_id": r.document_id,
                "filename": (r.meta or {}).get("filename"),
                "uploaded_by": (r.meta or {}).get("uploaded_by"),
            }
            contexts.append(context_info)

        return AskResponse(
            answer=answer,
            contexts=contexts,
            num_chunks_found=len(results),
            filtered_by_source_id=source_id,
            source_name=source.name,
            chat_id=chat.id,
            message_id=answer_message.id
        )

    except Exception as e:
        db.rollback()
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors du traitement de la question: {str(e)}"
        )