import re
from typing import Dict, List, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import extract, text
from app.models.discourse import Discourse
from app.models.discourse_topic import DiscourseTopics
from app.utils.date_normalizer import extract_date_from_text, normalize_french_date
from app.services.discourse_embedding import generate_embedding
from app.core.config import settings

def parse_question(question: str) -> Dict[str, Any]:
    """
    Analyse la question pour déterminer les filtres et l'intention.
    """
    parsed = {
        "date_normalized": None,
        "year": None,
        "topics": [],
        "location": None,
        "discourse_type": None,
        "is_list_request": False,
        "query_type": "semantic"
    }
    
    q_lower = question.lower()
    
    # 1. Date Exacte
    _, date_norm = extract_date_from_text(question)
    if date_norm:
        parsed["date_normalized"] = date_norm
        parsed["query_type"] = "exact"
        
    # 2. Année (si pas de date exacte)
    if not parsed["date_normalized"]:
        year_match = re.search(r'\b(20\d{2}|19\d{2})\b', question)
        if year_match:
            parsed["year"] = int(year_match.group(1))
            parsed["query_type"] = "year"

    # 3. Location (Detection basique)
    # Liste de villes communes ou algo plus complexe?
    common_locations = ["rabat", "casablanca", "tanger", "marrakech", "fes", "fès", "agadir", "dakla", "laayoune", "dakar", "abidjan", "paris", "new york"]
    for loc in common_locations:
        if loc in q_lower:
            parsed["location"] = loc
            # Si on a une location mais pas de date, ça influence le filtre
            if parsed["query_type"] == "semantic": 
                 # On garde semantic mais on filtrera par location
                 pass 
            break
            
    # 4. Type de discours
    if "allocution" in q_lower or "allocutions" in q_lower:
        parsed["discourse_type"] = "Allocution"
    elif "discours" in q_lower:
        parsed["discourse_type"] = "Discours"
    elif "message" in q_lower or "messages" in q_lower:
        parsed["discourse_type"] = "Message"
    elif "lettre" in q_lower or "lettres" in q_lower:
        parsed["discourse_type"] = "Lettre"
        
    # 5. Intention (Liste vs Réponse)
    list_keywords = ['liste', 'titres', 'quels sont', 'quelles sont', 'donne moi', 'citer']
    if any(k in q_lower for k in list_keywords):
        parsed["is_list_request"] = True
        if parsed["query_type"] == "semantic":
            parsed["query_type"] = "topic" # fallback assumption
            
    # 6. Topics detection (simple keyword match for now, or LLM?)
    # Pour l'instant on laisse vide, l'extraction de topics depuis une requête courte est dur sans LLM.
    # On pourrait utiliser les topics en base pour matcher.
    
    return parsed

def search_by_date(db: Session, source_id: int, date_normalized: str) -> List[Discourse]:
    return db.query(Discourse).filter(
        Discourse.source_id == source_id,
        Discourse.date_normalized == date_normalized
    ).all()

def search_by_year(db: Session, source_id: int, year: int) -> List[Discourse]:
    return db.query(Discourse).filter(
        Discourse.source_id == source_id,
        extract('year', Discourse.date_normalized) == year
    ).all()

def search_semantic(db: Session, source_id: int, query_embedding: List[float], top_k: int = 5) -> List[Discourse]:
    """Recherche vectorielle via PGVector <-> operator (L2 distance)"""
    return db.query(Discourse).filter(
        Discourse.source_id == source_id
    ).order_by(
        Discourse.embedding.l2_distance(query_embedding)
    ).limit(top_k).all()

def search_orchestrator(db: Session, source_id: int, question: str, parsed: Dict) -> List[Discourse]:
    """Orchestre la recherche selon le parsing."""
    results = []
    
    if parsed["date_normalized"]:
        results = search_by_date(db, source_id, parsed["date_normalized"])
    
    elif parsed["year"]:
        results = search_by_year(db, source_id, parsed["year"])
    
    # Si on demande TOUS les discours d'un type spécifique (ex: "toutes les allocutions")
    # On fait une recherche par type au lieu de sémantique
    elif parsed["discourse_type"] and parsed["is_list_request"]:
        # Recherche par type de discours
        query = db.query(Discourse).filter(
            Discourse.source_id == source_id,
            Discourse.discourse_type == parsed["discourse_type"]
        )
        
        # Si on a aussi une année, on filtre
        if parsed["year"]:
            query = query.filter(extract('year', Discourse.date_normalized) == parsed["year"])
            
        # Ordonner par date
        results = query.order_by(Discourse.date_normalized.desc()).all()
        
    # Si on a trouvé des résultats par date/année/type, on peut s'arrêter ou raffiner?
    # Si la recherche est "Discours de 2019 sur le climat", on a filtré par année.
    # Mais on veut aussi le climat.
    # Pour simplifier: Date/Année/Type est un filtre FORT.
    
    if not results and parsed["query_type"] in ["semantic", "topic"]:
        # Pour une demande de liste ou de topics, on augmente le Top K
        top_k = settings.VECTOR_SEARCH_TOP_K
        if parsed["is_list_request"]:
            top_k = max(top_k, 20) # Forcer un plus grand nombre de résultats pour les listes
            
        emb = generate_embedding(question)
        results = search_semantic(db, source_id, emb, top_k=top_k)
        
        # Stratégie hybride mot-clé: Si on demande un sujet spécifique comme "Fête du Trône"
        # On peut essayer de chercher dans le titre aussi via ILIKE
        # C'est rudimentaire mais efficace pour les titres officiels
        keywords = ["fête du trône", "fete du trone", "marche verte", "révolution du roi", "parlement"]
        q_lower = question.lower()
        for kw in keywords:
            if kw in q_lower:
                # Ajout des discours correspondants par titre
                keyword_results = db.query(Discourse).filter(
                    Discourse.source_id == source_id,
                    Discourse.title.ilike(f"%{kw}%")
                ).limit(20).all()
                
                # Fusionner sans doublons (basé sur ID)
                existing_ids = {r.id for r in results}
                for kr in keyword_results:
                    if kr.id not in existing_ids:
                        results.append(kr)
                        existing_ids.add(kr.id)
                break # On ne cherche qu'un mot clé principal pour l'instant

    # Filtrer par type de discours si spécifié (même après recherche sémantique)
    if parsed["discourse_type"] and results and not parsed["is_list_request"]:
        # Si on a un type spécifié mais que ce n'est pas une demande de liste complète
        # On filtre les résultats pour ne garder que ce type
        results = [r for r in results if r.discourse_type == parsed["discourse_type"]]

    return results
