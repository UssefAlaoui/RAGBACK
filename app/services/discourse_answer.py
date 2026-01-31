from typing import List, Dict
from app.models.discourse import Discourse
from app.core.llm import get_openai_client
from app.core.config import settings

def format_discourse_for_context(d: Discourse, include_full_text: bool = False) -> str:
    content = f"TITRE: {d.title}\nDATE: {d.date_raw}\nTYPE: {d.discourse_type}\n"
    if include_full_text:
        content += f"TEXTE:\n{d.full_text}\n"
    else:
        content += f"RÉSUMÉ:\n{d.summary}\n"
    return content

def generate_answer_exact(discourse: Discourse, question: str) -> str:
    client = get_openai_client()
    context = format_discourse_for_context(discourse, include_full_text=True)
    
    prompt = f"""
    CONTEXTE:
    {context[:30000]} # Tronquer large

    QUESTION: {question}

    Réponds à la question en te basant UNIQUEMENT sur le discours ci-dessus.
    
    IMPORTANT:
    - Si l'utilisateur demande d'EXTRAIRE, d'AFFICHER ou de LIRE le discours (ex: "extrait", "donne moi le texte", "affiche"), tu DOIS restituer le texte complet ou l'extrait demandé tel quel.
    - Ne fais pas de résumé si on te demande le texte.
    - Si la réponse n'y est pas, dis-le.
    """
    
    res = client.chat.completions.create(
        model=settings.OPENAI_CHAT_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=settings.DISCOURSE_TEMPERATURE
    )
    return res.choices[0].message.content

def generate_answer_list(discourses: List[Discourse], question: str) -> str:
    client = get_openai_client()
    # Pour une liste, on donne juste les métadonnées pour économiser des tokens
    context_parts = [format_discourse_for_context(d, include_full_text=False) for d in discourses]
    context = "\n---\n".join(context_parts)
    
    prompt = f"""
    Voici une liste de discours :
    {context[:30000]}

    QUESTION: {question}

    Génère une réponse synthétique ou une liste selon la demande.
    Cites les titres et dates.
    """
    
    res = client.chat.completions.create(
        model=settings.OPENAI_CHAT_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2
    )
    return res.choices[0].message.content

def generate_answer_semantic(discourses: List[Discourse], question: str) -> str:
    client = get_openai_client()
    # Mixte: Titres + Résumés (ou extraits si on avait des chunks)
    # Ici on utilise Summary.
    context_parts = [format_discourse_for_context(d, include_full_text=False) for d in discourses]
    context = "\n---\n".join(context_parts)
    
    prompt = f"""
    CONTEXTE (Extraits de discours pertinents):
    {context[:30000]}

    QUESTION: {question}

    Synthétise les informations de ces discours pour répondre.
    Cite tes sources (Titre/Date) quand tu énonces un fait.
    """
    
    res = client.chat.completions.create(
        model=settings.OPENAI_CHAT_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=settings.DISCOURSE_TEMPERATURE
    )
    return res.choices[0].message.content

def choose_answer_strategy(parsed_question: Dict, num_results: int) -> str:
    if num_results == 0:
        return "none"
    if parsed_question.get("query_type") == "exact" and num_results >= 1:
        # Prioriser l'affichage exact s'il y a une date précise, même s'il y a des doublons (on prend le premier)
        return "exact"
    if parsed_question.get("is_list_request") or parsed_question.get("query_type") == "year":
        return "list"
    return "semantic"
