from typing import List, Dict, Any
import json
from app.core.config import settings
from app.core.llm import get_openai_client

def extract_topics(discourse_text: str, discourse_title: str) -> List[Dict]:
    """
    Extrait les sujets principaux via OpenAI.
    Retourne une liste de dicts: [{"name": "topic", "confidence": 0.9}, ...]
    """
    client = get_openai_client()
    
    prompt = f"""
    Analyse le texte suivant et extrais les 3 à 7 thèmes principaux.
    Pour chaque thème, donne un score de confiance (0.0 à 1.0).
    Réponds UNIQUEMENT au format JSON valide :
    [
        {{"name": "Développement économique", "confidence": 0.95}},
        {{"name": "Diplomatie", "confidence": 0.80}}
    ]

    TITRE: {discourse_title}
    TEXTE: {discourse_text[:10000]}
    """
    
    try:
        response = client.chat.completions.create(
            model=settings.OPENAI_CHAT_MODEL,
            messages=[
                {"role": "system", "content": "Tu es un extracteur de thèmes JSON. Tu ne réponds QUE du JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            response_format={"type": "json_object"}
        )
        
        content = response.choices[0].message.content
        data = json.loads(content)
        
        # Gérer format {"topics": [...]} ou liste directe
        if isinstance(data, dict):
            if "topics" in data:
                return data["topics"]
            # Si c'est un dict mais pas de clé topics connue, essayer de voir si c'est les clés
            return [] 
        if isinstance(data, list):
            return data
            
        return []
    except Exception as e:
        print(f"Error extracting topics: {e}")
        return []

def extract_topics_batch(discourses: List[Dict]) -> List[List[Dict]]:
    results = []
    for d in discourses:
        topics = extract_topics(d.get('text', ''), d.get('title', ''))
        results.append(topics)
    return results

def normalize_topic_name(topic: str) -> str:
    """Normalisation simple des topics (minuscules, strip)."""
    if not topic:
        return ""
    return topic.lower().strip()

def filter_low_confidence_topics(topics: List[Dict], threshold: float = 0.5) -> List[Dict]:
    """Filtre les topics sous le seuil de confiance."""
    return [t for t in topics if t.get('confidence', 0) >= threshold]
