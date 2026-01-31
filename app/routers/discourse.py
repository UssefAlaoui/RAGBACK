import os
import hashlib
import tempfile
import shutil
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.source import Source
from app.models.document import Document
from app.models.chat import Chat
from app.models.chat_message import ChatMessage
from app.schemas.discourse import AskDiscourseResponse

# Services & Utils
from app.utils.pdf_parser import (
    extract_text_pdf_clean, 
    detect_discourse_boundaries, 
    extract_discourse_block, 
    parse_discourse_header,
    validate_metadata
)
from app.services.discourse_summary import generate_summary
from app.services.discourse_topics import extract_topics, filter_low_confidence_topics
from app.services.discourse_embedding import generate_embedding
from app.services.discourse_storage import (
    store_discourse, 
    store_import_log, 
    check_discourse_exists
)
from app.services.discourse_search import parse_question, search_orchestrator
from app.services.discourse_answer import (
    choose_answer_strategy, 
    generate_answer_exact, 
    generate_answer_list, 
    generate_answer_semantic
)

router = APIRouter()

# Logic moved to app.services.discourse_orchestrator
from app.services.discourse_orchestrator import orchestrate_discourse_import

@router.post("/upload-discourse/")
async def upload_discourse_file(
    files: List[UploadFile] = File(...),
    source_id: int = Form(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Endpoint d'upload et de traitement des discours.
    """
    source = db.query(Source).filter(Source.id == source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")

    results = {
        "num_discourses": 0,
        "created_ids": [],
        "errors": []
    }

    for file in files:
        try:
            # Hashage
            content = await file.read()
            file_hash = hashlib.sha256(content).hexdigest()
            await file.seek(0)
            
            # Vérification existence
            if check_discourse_exists(db, file_hash):
                store_import_log(db, {
                    "source_id": source_id,
                    "filename": file.filename,
                    "status": "failed",
                    "error_log": "File already exists"
                })
                continue
                
            # Sauvegarde tmp
            with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                shutil.copyfileobj(file.file, tmp)
                tmp_path = tmp.name
                
            try:
                # Orchestration
                ids = orchestrate_discourse_import(tmp_path, source_id, file_hash, db)
                
                # Création Document (pour traçabilité et check_exists futur)
                doc = Document(
                    title=file.filename,
                    source_id=source_id,
                    uploaded_by=current_user.id,
                    creusr=current_user.id,
                    filename=file.filename,
                    mime_type=file.content_type,
                    file_size=len(content),
                    file_hash=file_hash
                )
                db.add(doc)
                db.commit()
                
                results["created_ids"].extend(ids)
                results["num_discourses"] += len(ids)
                
                store_import_log(db, {
                    "source_id": source_id,
                    "filename": file.filename,
                    "num_discourses": len(ids),
                    "status": "success"
                })
                
            finally:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
                    
        except Exception as e:
            results["errors"].append({"filename": file.filename, "error": str(e)})
            store_import_log(db, {
                "source_id": source_id,
                "filename": file.filename,
                "status": "failed",
                "error_log": str(e)
            })
            
    return results

def create_or_get_chat(db: Session, user_id: int, source_id: int, question: str, chat_id: Optional[int]) -> Chat:
    if chat_id:
        chat = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == user_id).first()
        if not chat:
            raise HTTPException(status_code=404, detail="Chat introuvable")
        return chat
    
    # Nouveau chat
    chat_title = question[:50] + "..." if question else "Nouvelle conversation"
    chat = Chat(user_id=user_id, source_id=source_id, title=chat_title)
    db.add(chat)
    db.commit()
    db.refresh(chat)
    return chat

@router.post("/ask-discourse/", response_model=AskDiscourseResponse)
async def ask_about_discourse(
    question: str = Form(...),
    source_id: int = Form(...),
    chat_id: int = Form(None),
    top_k: int = Form(5),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Endpoint de question/réponse sur les discours.
    """
    # 1. Gestion du Chat et Historique
    chat = create_or_get_chat(db, current_user.id, source_id, question, chat_id)
    
    # Sauvegarde question
    db.add(ChatMessage(
        chat_id=chat.id,
        user_id=current_user.id,
        message_type="question",
        content=question
    ))
    db.commit()
    
    # 2. Parsing de la question
    parsed_question = parse_question(question)
    
    # 3. Recherche
    results = search_orchestrator(db, source_id, question, parsed_question)
    
    # 4. Stratégie de réponse
    strategy = choose_answer_strategy(parsed_question, len(results))
    
    answer = ""
    if strategy == "none":
        answer = "Aucun discours correspondant n'a été trouvé."
    elif strategy == "exact":
        # On suppose results[0] est le bon
        answer = generate_answer_exact(results[0], question)
    elif strategy == "list":
        answer = generate_answer_list(results, question)
    else: # semantic
        answer = generate_answer_semantic(results, question)
        
    # 5. Sauvegarde réponse
    db.add(ChatMessage(
        chat_id=chat.id,
        user_id=current_user.id,
        message_type="answer",
        content=answer
    ))
    db.commit()
    
    # 6. Réponse API
    return AskDiscourseResponse(
        answer=answer,
        source_discourse_ids=[d.id for d in results],
        source_titles=[d.title for d in results],
        query_type=parsed_question["query_type"],
        num_results=len(results),
        chat_id=chat.id
    )
