import os
import io
import json
import hashlib
import uuid
import traceback
import tempfile
import re
from typing import List, Optional, Tuple
from datetime import datetime

import fitz  # PyMuPDF
from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import Integer, func, cast, String, text
from openai import OpenAI

from app.core.config import settings
from app.core.security import get_current_user
from app.database.database import get_db
from app.models.user import User
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.source import Source
from app.models.chat import Chat
from app.models.chat_message import ChatMessage
from app.schemas.chat import AskResponse

router = APIRouter()

# ============================================================================
# Constants
# ============================================================================
# Mapping des mois français vers leur numéro (pour normalisation des dates)
FRENCH_MONTHS = {
    'janvier': '01', 'février': '02', 'fevrier': '02', 'mars': '03',
    'avril': '04', 'mai': '05', 'juin': '06', 'juillet': '07',
    'août': '08', 'aout': '08', 'septembre': '09', 'octobre': '10',
    'novembre': '11', 'décembre': '12', 'decembre': '12'
}

# ============================================================================
# OpenAI client
# ============================================================================
# ============================================================================
# OpenAI client
# ============================================================================
# _client = None
# def get_openai_client() -> OpenAI:
#     global _client
#     if _client is None:
#         _client = OpenAI(api_key=settings.OPENAI_API_KEY)
#     return _client

from app.core.llm import get_openai_client


# ============================================================================
# PDF extraction (footer-safe)
# ============================================================================
def extract_text_pdf_no_footer(file_path: str) -> str:
    """
    Extrait le texte d'un PDF en filtrant les footers répétitifs.
    
    Cette fonction supprime les lignes correspondant à des patterns de footer
    communs (titres de volume, numéros de page, etc.) pour éviter qu'ils
    perturbent l'indexation sémantique.
    
    Args:
        file_path: Chemin vers le fichier PDF
        
    Returns:
        Texte extrait et nettoyé, pages séparées par des sauts de ligne simples
        (pas de double saut pour éviter les coupures artificielles)
    """
    # Patterns améliorés pour capturer tous les formats de footer
    footer_patterns = [
        r'^\d{1,3}\s+Discours\s+et\s+Messages.*',  # "21 Discours et Messages..."
        r'Discours\s+et\s+Messages\s+de\s+S\.?M\.?\s+.*',  # "Discours et Messages de S.M..."
        r'Discours\s+et\s+Messages\s+de\s+Sa\s+Majesté.*',  # "Discours et Messages de Sa Majesté..."
        r'Volume\s+[IVX]+.*',  # "Volume VI..."
        r'Volume\s+\d+.*',  # "Volume 6..."
        r'^\d{1,4}\s*-\s*\d{4}\s*-\s*\d{4}$',  # "2019 - 2024"
        r'^\d{1,3}$',  # Numéros de page simples "21"
        r'^\s*\d+\s*$',  # Numéros de page avec espaces
        r'^\d{1,3}\s+-\s+\d{4}\s+-\s+\d{4}$',  # "21 - 2019 - 2024"
    ]
    footer_regex = re.compile('|'.join(footer_patterns), re.IGNORECASE)

    doc = fitz.open(file_path)
    all_lines = []

    for page in doc:
        lines = page.get_text("text").splitlines()
        clean_lines = [
            l.strip() for l in lines
            if l.strip() and not footer_regex.match(l.strip())
        ]
        # Ajouter les lignes propres, en préservant la structure
        if clean_lines:
            all_lines.extend(clean_lines)

    doc.close()
    
    # Rejoindre avec des sauts de ligne simples pour préserver la continuité
    # Les paragraphes réels sont séparés par des sauts de ligne doubles dans le PDF
    # On utilise un seul saut de ligne pour éviter les coupures artificielles entre pages
    return "\n".join(all_lines)


# ============================================================================
# Date normalization
# ============================================================================
def normalize_french_date(date_str: str) -> Optional[str]:
    """
    Normalise une date française en format ISO (YYYY-MM-DD).
    
    Convertit une date au format "5 janvier 2022" en "2022-01-05".
    Cette normalisation permet des comparaisons fiables entre dates.
    
    Args:
        date_str: Date au format français (ex: "5 janvier 2022")
        
    Returns:
        Date normalisée au format ISO (YYYY-MM-DD) ou None si invalide
    """
    if not date_str:
        return None
    
    # Pattern pour extraire jour, mois et année
    pattern = re.compile(
        r'(\d{1,2})\s+(janvier|février|fevrier|mars|avril|mai|juin|juillet|août|aout|septembre|octobre|novembre|décembre|decembre)\s+(\d{4})',
        re.IGNORECASE
    )
    
    # Chercher dans le texte original et en minuscules
    match = pattern.search(date_str)
    if not match:
        # Essayer en minuscules
        match = pattern.search(date_str.lower())
        if not match:
            return None
    
    day, month_name, year = match.groups()
    month = FRENCH_MONTHS.get(month_name.lower())
    
    if not month:
        return None
    
    try:
        # Valider que la date est valide (ex: pas de 32 janvier)
        datetime(int(year), int(month), int(day))
        return f"{year}-{month}-{day.zfill(2)}"
    except ValueError:
        return None


def extract_date_from_text(text: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Extrait et normalise une date depuis un texte.
    
    Supporte plusieurs formats :
    - "25 Février 2019"
    - "25 février 2019"
    - "25 Fevrier 2019"
    - "8 avril 2019"
    
    Args:
        text: Texte contenant potentiellement une date
        
    Returns:
        Tuple (date_brute, date_normalisee) où date_brute est au format français
        et date_normalisee est au format ISO, ou (None, None) si aucune date trouvée
    """
    # Pattern amélioré pour capturer les dates avec ou sans accents
    pattern = re.compile(
        r'(\d{1,2})\s+(janvier|février|fevrier|mars|avril|mai|juin|juillet|août|aout|septembre|octobre|novembre|décembre|decembre|Février|Fevrier|FÉVRIER|FÉVRIER)\s+(\d{4})',
        re.IGNORECASE
    )
    
    match = pattern.search(text)
    if not match:
        return None, None
    
    date_raw = match.group()
    date_normalized = normalize_french_date(date_raw)
    
    return date_raw, date_normalized


# ============================================================================
# Discourse structure
# ============================================================================
class DiscourseBlock:
    """
    Représente un bloc de discours extrait d'un document.
    
    Chaque discours est une unité sémantique principale qui peut être
    identifiée indépendamment par son titre, sa date et son type.
    """
    def __init__(self, discourse_id: int, title: str, date: str, date_normalized: Optional[str], 
                 discourse_type: str, text: str):
        self.discourse_id = discourse_id
        self.title = title
        self.date = date  # Date au format français (ex: "5 janvier 2022")
        self.date_normalized = date_normalized  # Date normalisée ISO (ex: "2022-01-05")
        self.type = discourse_type
        self.text = text


# ============================================================================
# Discourse extraction
# ============================================================================
def extract_discourses(text: str) -> List[DiscourseBlock]:
    """
    Extrait les discours/messages d'un texte en détectant leurs débuts.
    
    LOGIQUE DE DÉCOUPAGE:
    - Détecte les débuts de discours via des motifs textuels fiables
    - Chaque discours est une unité sémantique principale
    - Aucun mélange entre discours différents n'est autorisé
    - Les discours sont identifiés par leur titre, date et type
    
    Patterns détectés:
    - "Discours de Sa Majesté le Roi..."
    - "Message de S.M. le Roi..."
    - "Allocution de Sa Majesté..."
    - "Lettre de Sa Majesté le Roi..."
    - "Déclaration de Sa Majesté..."
    - "Message de S.M. le Roi Mohammed VI..."
    
    Args:
        text: Texte complet extrait du PDF
        
    Returns:
        Liste des blocs de discours détectés, dans l'ordre d'apparition
    """
    # Pattern amélioré pour détecter les débuts de discours
    # Supporte plusieurs variantes d'écriture (S.M., Sa Majesté, etc.)
    # Capture aussi les variantes avec "Mohammed VI" ou "le Roi"
    pattern = re.compile(
        r'(Message|Discours|Allocution|Lettre|Déclaration)\s+de\s+'
        r'(?:S\.?M\.?\s+(?:le\s+)?(?:Roi\s+)?(?:Mohammed\s+VI\s+)?|'
        r'Sa\s+Majest[eé]\s+(?:le\s+)?(?:Roi\s+)?(?:Mohammed\s+VI\s+)?)'
        r'.*?(?=\n|$)',
        re.IGNORECASE | re.MULTILINE | re.DOTALL
    )
    
    matches = list(pattern.finditer(text))
    
    if not matches:
        # Aucun discours détecté - retourner le texte entier comme un seul bloc
        # avec un identifiant spécial
        date_raw, date_normalized = extract_date_from_text(text)
        return [DiscourseBlock(
            discourse_id=0,
            title=text.split("\n")[0][:300] if text else "Document sans structure de discours",
            date=date_raw or "",
            date_normalized=date_normalized,
            discourse_type="Document",
            text=text
        )]
    
    discourses = []

    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        block = text[start:end].strip()
        
        if not block:
            continue

        # Extraire la date (format français et normalisé)
        date_raw, date_normalized = extract_date_from_text(block)

        # Titre = première ligne du discours (limité à 300 caractères)
        title_lines = block.split("\n")
        title = title_lines[0].strip()[:300] if title_lines else "Sans titre"

        discourses.append(
            DiscourseBlock(
                discourse_id=i,
                title=title,
                date=date_raw or "",
                date_normalized=date_normalized,
                discourse_type=m.group(1),
                text=block
            )
        )

    return discourses


# ============================================================================
# Chunking strictly INSIDE a discourse
# ============================================================================
def chunk_discourse(text: str, max_words: int = 2500) -> List[str]:
    """
    Découpe un discours en chunks en respectant les paragraphes.
    
    LOGIQUE DE CHUNKING:
    - Le découpage se fait UNIQUEMENT à l'intérieur d'un même discours
    - Si un discours fait moins de max_words, il reste en UN SEUL chunk
    - Respecte les paragraphes (séparés par des sauts de ligne doubles)
    - Maintient la continuité du texte
    - Aucun chunk ne contient de fragments de plusieurs discours
    - Ne coupe JAMAIS au milieu d'une phrase
    
    Si un discours est trop long (> max_words), il est subdivisé en sous-chunks
    en respectant UNIQUEMENT les limites de paragraphes réels (sauts de ligne doubles).
    
    Args:
        text: Texte complet d'un discours
        max_words: Nombre maximum de mots par chunk (défaut: 2500)
                  Augmenté pour éviter les découpages inutiles de discours moyens
        
    Returns:
        Liste des chunks du discours, dans l'ordre d'apparition
    """
    if not text or not text.strip():
        return []
    
    text = text.strip()
    total_words = len(text.split())
    
    # Si le discours fait moins de max_words, retourner en un seul chunk
    if total_words <= max_words:
        return [text]
    
    # Normaliser les sauts de ligne multiples en doubles sauts
    normalized_text = re.sub(r'\n{3,}', '\n\n', text)
    
    # Séparer UNIQUEMENT par paragraphes réels (sauts de ligne doubles)
    # On ne crée PAS de paragraphes artificiels basés sur les majuscules
    paragraphs = [p.strip() for p in normalized_text.split('\n\n') if p.strip()]
    
    # Si pas de paragraphes détectés (pas de sauts doubles), utiliser le texte entier
    if not paragraphs or len(paragraphs) == 1:
        # Si le texte est trop long même sans paragraphes, on doit le découper
        # mais on essaie de trouver des points de coupure naturels (phrases)
        if total_words > max_words:
            # Découper par phrases (points finaux suivis d'espaces)
            sentences = re.split(r'([.!?]\s+)', text)
            chunks = []
            current_chunk = ""
            current_word_count = 0
            
            i = 0
            while i < len(sentences):
                sentence = sentences[i]
                if i + 1 < len(sentences):
                    sentence += sentences[i + 1]  # Inclure le séparateur
                    i += 2
                else:
                    i += 1
                
                sentence_words = len(sentence.split())
                
                if current_word_count + sentence_words > max_words and current_chunk:
                    chunks.append(current_chunk.strip())
                    current_chunk = sentence
                    current_word_count = sentence_words
                else:
                    current_chunk += sentence
                    current_word_count += sentence_words
            
            if current_chunk.strip():
                chunks.append(current_chunk.strip())
            
            return chunks if chunks else [text]
        else:
            return [text]
    
    # Découper par paragraphes réels
    chunks = []
    current_chunk = ""
    current_word_count = 0

    for paragraph in paragraphs:
        if not paragraph.strip():
            continue
            
        paragraph_word_count = len(paragraph.split())
        
        # Si l'ajout de ce paragraphe dépasse la limite ET qu'on a déjà du contenu
        if current_word_count + paragraph_word_count > max_words and current_chunk:
            # Finaliser le chunk actuel
            chunks.append(current_chunk.strip())
            # Commencer un nouveau chunk avec ce paragraphe
            current_chunk = paragraph
            current_word_count = paragraph_word_count
        else:
            # Ajouter le paragraphe au chunk actuel
            if current_chunk:
                current_chunk += "\n\n" + paragraph
            else:
                current_chunk = paragraph
            current_word_count += paragraph_word_count

    # Ajouter le dernier chunk s'il contient du texte
    if current_chunk.strip():
        chunks.append(current_chunk.strip())

    return chunks if chunks else [text]


# ============================================================================
# Embeddings
# ============================================================================
def generate_embeddings_batch(texts: List[str]) -> List[List[float]]:
    """
    Génère les embeddings pour une liste de textes via l'API OpenAI.
    
    Args:
        texts: Liste des textes à encoder
        
    Returns:
        Liste des vecteurs d'embedding (chaque vecteur est une liste de floats)
    """
    if not texts:
        return []
    
    client = get_openai_client()
    res = client.embeddings.create(
        model=settings.OPENAI_EMBEDDING_MODEL,
        input=texts
    )
    return [e.embedding for e in res.data]


# ============================================================================
# Upload files
# ============================================================================
@router.post("/upload-files/")
async def upload_files(
    files: list[UploadFile] = File(...),
    source_id: int = Form(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    created_docs = []
    ignored = []
    total_discourses = 0

    source = db.query(Source).filter(Source.id == source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source non trouvée")

    from app.services.discourse_orchestrator import orchestrate_discourse_import
    from app.services.discourse_storage import store_import_log, check_discourse_exists

    for file in files:
        safe_name = os.path.basename(file.filename)
        # Use UUID to prevent collision
        tmp_path = os.path.join(tempfile.gettempdir(), f"{uuid.uuid4()}_{safe_name}")
        content = await file.read()

        with open(tmp_path, "wb") as f:
            f.write(content)

        file_hash = hashlib.sha256(content).hexdigest()
        if check_discourse_exists(db, file_hash):
             ignored.append({"filename": safe_name, "reason": "Déjà importé"})
             if os.path.exists(tmp_path):
                 os.remove(tmp_path)
             continue

        try:
            # Orchestration via new service
            ids = orchestrate_discourse_import(tmp_path, source_id, file_hash, db)

            # Create Document record for tracking (same logic as in discourse.py)
            doc = Document(
                title=safe_name,
                source_id=source_id,
                uploaded_by=current_user.id,
                creusr=current_user.id,
                filename=safe_name,
                mime_type=file.content_type,
                file_size=len(content),
                file_hash=file_hash,
            )
            db.add(doc)
            db.commit()
            db.refresh(doc)
            
            created_docs.append({"id": doc.id, "filename": doc.filename})
            total_discourses += len(ids)

            store_import_log(db, {
                "source_id": source_id,
                "filename": safe_name,
                "num_discourses": len(ids),
                "status": "success"
            })

        except Exception as e:
            db.rollback()
            ignored.append({"filename": safe_name, "reason": str(e)})
            store_import_log(db, {
                "source_id": source_id,
                "filename": safe_name,
                "status": "failed",
                "error_log": str(e)
            })

        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    return {
        "documents_created": created_docs,
        "ignored_files": ignored,
        "total_chunks": total_discourses # Keeping key name for compatibility but now it counts discourses
    }


# ============================================================================
# Chat history
# ============================================================================
def get_chat_history(db: Session, chat_id: int, n=5):
    msgs = db.query(ChatMessage).filter(
        ChatMessage.chat_id == chat_id
    ).order_by(ChatMessage.created_at.desc()).limit(n * 2).all()

    return [{"role": "user" if m.message_type == "question" else "assistant", "content": m.content}
            for m in reversed(msgs)]


# ============================================================================
# Ask endpoint
# ============================================================================
@router.post("/ask/", response_model=AskResponse)
async def ask_question(
    question: str = Form(...),
    source_id: int = Form(...),
    chat_id: int = Form(None),
    top_k: int = Form(5),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        source = db.query(Source).filter(Source.id == source_id).first()
        if not source:
            raise HTTPException(status_code=404, detail="Source introuvable")

        from app.services.discourse_search import parse_question, search_orchestrator
        from app.services.discourse_answer import choose_answer_strategy, generate_answer_exact, generate_answer_list, generate_answer_semantic

        # 1. Gestion du Chat et Historique (Simplifié pour compatibilité)
        if not chat_id:
            chat_title = question[:100] if question else "Nouvelle conversation"
            chat = Chat(user_id=current_user.id, source_id=source_id, title=chat_title)
            db.add(chat)
            db.commit()
            db.refresh(chat)
        else:
            chat = db.query(Chat).filter(Chat.id == chat_id).first()
            if not chat:
                raise HTTPException(status_code=404, detail="Chat introuvable")

        db.add(ChatMessage(
            chat_id=chat.id,
            user_id=current_user.id,
            message_type="question",
            content=question
        ))
        db.commit()

        # 2. Parsing & Search (New Logic)
        parsed_question = parse_question(question)
        discourses = search_orchestrator(db, source_id, question, parsed_question)
        
        # 3. Stratégie de réponse
        strategy = choose_answer_strategy(parsed_question, len(discourses))
        
        answer = ""
        if strategy == "none":
            answer = "Aucun discours correspondant n'a été trouvé."
        elif strategy == "exact":
            answer = generate_answer_exact(discourses[0], question)
        elif strategy == "list":
            answer = generate_answer_list(discourses, question)
        else: # semantic
            answer = generate_answer_semantic(discourses, question)
            
        # 4. Sauvegarde réponse
        db.add(ChatMessage(
            chat_id=chat.id,
            user_id=current_user.id,
            message_type="answer",
            content=answer
        ))
        db.commit()
        
        # 5. Mapping vers AskResponse pour compatibilité Frontend
        # AskResponse: answer, source_documents (List with title, date...), chat_id, suggestions
        
        source_docs = []
        for d in discourses:
            source_docs.append({
                "title": d.title,
                "date": d.date_raw or "",
                "type": d.discourse_type,
                "url": "#", # Placeholder
                "score": 0.0 # On n'a pas le score facilement ici sans refactorer search_orchestrator, pas grave
            })
            
        return AskResponse(
            answer=answer,
            contexts=[{
                "content": "Contenu du discours",  # Placeholder ou contenu réel si pertinent
                "document_id": 0,
                "filename": d.get("title"),
                "chunk_index": 0,
                "metadata": {
                    "title": d.get("title"),
                    "date": d.get("date"),
                    "type": d.get("type")
                }
            } for d in source_docs],
            num_chunks_found=len(source_docs),
            filtered_by_source_id=source_id,
            source_name=source.name,
            chat_id=chat.id,
            message_id=None
        )

    except Exception as e:
        print(f"Error in ask_question: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=str(e))
