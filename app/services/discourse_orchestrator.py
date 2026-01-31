from typing import List, Dict
from sqlalchemy.orm import Session

# Utils & Services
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
from app.services.discourse_storage import store_discourse

def orchestrate_discourse_import(file_path: str, source_id: int, file_hash: str, db: Session) -> List[int]:
    """
    Orchestre tout le workflow d'import d'un fichier PDF.
    """
    created_ids = []
    
    # 1. Extraction Texte
    full_text = extract_text_pdf_clean(file_path)
    if not full_text:
        return []

    # 2. Découpage
    boundaries = detect_discourse_boundaries(full_text)
    
    # Si aucun discours détecté, on traite le fichier entier comme un seul discours
    if not boundaries:
        boundaries = [(0, len(full_text))]

    # 3. Traitement de chaque bloc
    for start, end in boundaries:
        block_text = extract_discourse_block(full_text, start, end)
        if not block_text.strip():
            continue
            
        # 4. Parsing Metadata
        metadata = parse_discourse_header(block_text)
        
        # Validation minimale
        if not validate_metadata(metadata):
            metadata['title'] = metadata.get('title', 'Sans titre')
            
        # 5. LLM: Résumé
        summary = generate_summary(
            block_text, 
            metadata.get('discourse_type', 'Discours'), 
            metadata.get('date_raw', '')
        )
        
        # 6. LLM: Topics
        raw_topics = extract_topics(block_text, metadata.get('title', ''))
        topics = filter_low_confidence_topics(raw_topics)
        
        # 7. LLM: Embedding
        text_to_embed = f"{metadata.get('title')} {metadata.get('date_raw')} {summary}"
        embedding = generate_embedding(text_to_embed)
        
        # 8. Stockage
        discourse_data = {
            "source_id": source_id,
            "title": metadata.get('title'),
            "date_raw": metadata.get('date_raw'),
            "date_normalized": metadata.get('date_normalized'),
            "discourse_type": metadata.get('discourse_type', 'Autre'),
            "location": metadata.get('location'),
            "summary": summary,
            "full_text": block_text,
            "embedding": embedding,
            "topics": topics
        }
        
        discourse = store_discourse(db, discourse_data)
        created_ids.append(discourse.id)
        
    return created_ids
