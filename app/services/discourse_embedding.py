from typing import List
from app.core.config import settings
from app.core.llm import get_openai_client

def generate_embedding(text: str) -> List[float]:
    """
    Génère l'embedding pour un texte unique.
    """
    if not text:
        return []
    
    client = get_openai_client()
    res = client.embeddings.create(
        model=settings.DISCOURSE_EMBEDDING_MODEL,
        input=text
    )
    return res.data[0].embedding

def generate_embeddings_batch(texts: List[str]) -> List[List[float]]:
    """
    Génère des embeddings en batch.
    """
    if not texts:
        return []
    
    # OpenAI autorise des batchs, la lib gère l'appel
    client = get_openai_client()
    res = client.embeddings.create(
        model=settings.DISCOURSE_EMBEDDING_MODEL,
        input=texts
    )
    
    # Assurons-nous que l'ordre est respecté (OpenAI garantit l'ordre)
    return [d.embedding for d in res.data]

def validate_embedding(embedding: List[float]) -> bool:
    """Vérifie la dimension de l'embedding."""
    if not embedding:
        return False
    return len(embedding) == settings.DISCOURSE_EMBEDDING_DIMENSION
