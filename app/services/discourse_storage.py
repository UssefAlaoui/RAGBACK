from sqlalchemy.orm import Session
from typing import Dict, List, Optional, Any
from app.models.discourse import Discourse
from app.models.discourse_topic import DiscourseTopics
from app.models.import_log import ImportLog
from app.models.document import Document
from app.schemas.discourse import DiscourseCreate

def store_discourse(db: Session, discourse_data: Dict) -> Discourse:
    """
    Crée une entrée Discourse et ses topics associés.
    """
    # Création de l'objet Discourse
    # On filtre les clés pour ne garder que celles du modèle
    # discourse_data doit correspondre aux champs (title, date_raw, etc.)
    
    # Extraire les topics pour traitement séparé
    topics_data = discourse_data.pop('topics', [])
    
    # Validation basique
    if not discourse_data.get('source_id'):
        raise ValueError("source_id is required")

    # Mappage pydantic -> dict si nécessaire ou direct
    # Si discourse_data est un dict pure:
    db_discourse = Discourse(**discourse_data)
    db.add(db_discourse)
    db.commit()
    db.refresh(db_discourse)
    
    # Stockage des topics
    if topics_data:
        store_discourse_topics(db, db_discourse.id, topics_data)
        
    return db_discourse

def store_discourse_topics(db: Session, discourse_id: int, topics: List[Dict]) -> None:
    """
    Crée les entrées DiscourseTopics.
    topics: liste de dicts {"name": str, "confidence": float}
    """
    for t in topics:
        db_topic = DiscourseTopics(
            discourse_id=discourse_id,
            topic_name=t.get('name', ''),
            confidence=t.get('confidence', 0.0)
        )
        db.add(db_topic)
    db.commit()

def store_import_log(db: Session, import_result: Dict) -> ImportLog:
    """
    Enregistre le résultat de l'import.
    """
    db_log = ImportLog(
        source_id=import_result.get('source_id'),
        filename=import_result.get('filename'),
        num_discourses=import_result.get('num_discourses', 0),
        status=import_result.get('status', 'unknown'),
        error_log=import_result.get('error_log')
    )
    db.add(db_log)
    db.commit()
    db.refresh(db_log)
    return db_log

def check_discourse_exists(db: Session, file_hash: str) -> bool:
    """
    Vérifie si un fichier a déjà été importé via la table Document.
    """
    existing = db.query(Document).filter(Document.file_hash == file_hash).first()
    return existing is not None
