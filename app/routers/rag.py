import os
import io
import json
import hashlib
import uuid
import traceback
import tempfile
from typing import List
from pathlib import Path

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
from app.models.document_chunk import DocumentChunk

router = APIRouter()


# === Get Available Sources Endpoint ===
@router.get("/sources/")
async def get_sources(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Récupère la liste des sources disponibles dans la base de données"""
    try:
        sources = db.query(DocumentChunk.source).distinct().all()
        source_list = [s[0] for s in sources]
        return JSONResponse({
            "sources": source_list,
            "count": len(source_list)
        })
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors de la récupération des sources: {str(e)}"
        )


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
    source: str = Form(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        created = 0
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
                # Extraire le texte du PDF
                text = extract_text(temp_path)
                
                # Découper en chunks
                chunks = chunk_text(text)
                
                for ch in chunks:
                    doc_hash = hashlib.sha256(ch.encode("utf-8")).hexdigest()
                    
                    # Vérifier si le chunk existe déjà
                    exists = (
                        db.query(DocumentChunk)
                        .filter(DocumentChunk.doc_hash == doc_hash)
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
                        source=source,  # Source dans un champ séparé
                        meta={
                            "filename": file.filename,
                            "uploaded_by": getattr(current_user, "email", None),
                        },
                        embedding=embedding,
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
@router.post("/ask/")
async def ask_question(
    question: str = Form(...),
    source: str = Form(...),  # Paramètre OBLIGATOIRE pour filtrer par source
    top_k: int = Form(3),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        if top_k <= 0 or top_k > 50:
            top_k = 3
            
        # Générer l'embedding de la question
        q_emb = get_embedding(question)
        
        # Recherche de similarité avec pgvector UNIQUEMENT dans la source spécifiée
        results: List[DocumentChunk] = (
            db.query(DocumentChunk)
            .filter(DocumentChunk.source == source)  
            .order_by(DocumentChunk.embedding.l2_distance(q_emb))
            .limit(top_k)
            .all()
        )
        
        # Si aucun chunk trouvé pour cette source, retourner une erreur
        if not results:
            return JSONResponse({
                "answer": f"Aucun document trouvé pour la source '{source}'. Veuillez vérifier que des documents ont été uploadés avec cette source.",
                "contexts": [],
                "num_chunks_found": 0,
                "filtered_by_source": source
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
        chat = client.chat.completions.create(
            model=settings.OPENAI_CHAT_MODEL,
            messages=messages,
            temperature=0.2,
        )
        
        answer = chat.choices[0].message.content if chat.choices else ""
        
        # Préparer les contextes avec la source
        contexts = []
        for r in results:
            context_info = {
                "source": r.source,
                "content": r.content[:200] + "..." if len(r.content) > 200 else r.content,
                **(r.meta or {})
            }
            contexts.append(context_info)
        
        return JSONResponse({
            "answer": answer,
            "contexts": contexts,
            "num_chunks_found": len(results),
            "filtered_by_source": source if source else "all"
        })
        
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors du traitement de la question: {str(e)}"
        )