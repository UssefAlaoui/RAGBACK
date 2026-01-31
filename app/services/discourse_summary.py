from typing import List, Dict, Optional
from app.core.config import settings
from app.core.llm import get_openai_client

def generate_summary(discourse_text: str, discourse_type: str, date: str) -> str:
    """
    Génère un résumé via OpenAI.
    """
    client = get_openai_client()
    
    prompt = f"""
    Tu es un expert en analyse de discours officiels.
    
    CONTEXTE:
    Type: {discourse_type}
    Date: {date}
    
    TÂCHE:
    Fais un résumé structuré et fidèle du texte ci-dessous.
    Le résumé doit faire entre {settings.DISCOURSE_SUMMARY_MIN_WORDS} et {settings.DISCOURSE_SUMMARY_MAX_WORDS} mots.
    Concentre-toi sur les points clés, les annonces et les directives royales.
    
    TEXTE À RÉSUMER:
    {discourse_text[:15000]}  # Tronquer pour éviter dépassement tokens
    """
    
    response = client.chat.completions.create(
        model=settings.OPENAI_CHAT_MODEL,
        messages=[
            {"role": "system", "content": "Tu es un assistant spécialisé dans le résumé de documents officiels."},
            {"role": "user", "content": prompt}
        ],
        temperature=settings.DISCOURSE_TEMPERATURE,
        max_tokens=600
    )
    
    return response.choices[0].message.content.strip()

def generate_summary_batch(discourses: List[Dict]) -> List[str]:
    """
    Génère des résumés en série.
    Note: Pour l'instant nous faisons séquentiel, mais on pourrait paralléliser ou batcher.
    """
    summaries = []
    for d in discourses:
        try:
            summary = generate_summary(d.get('text', ''), d.get('type', 'Discours'), d.get('date', ''))
            summaries.append(summary)
        except Exception as e:
            print(f"Error generating summary for {d.get('title', 'Unknown')}: {e}")
            summaries.append("Erreur lors de la génération du résumé.")
    return summaries

def validate_summary_quality(summary: str, min_words: int = 200) -> bool:
    """Vérifie la qualité basique du résumé (longueur)."""
    if not summary:
        return False
    return len(summary.split()) >= min_words
