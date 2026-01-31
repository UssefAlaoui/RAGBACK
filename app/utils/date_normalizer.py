import re
from datetime import datetime
from typing import Optional, Tuple

FRENCH_MONTHS = {
    'janvier': '01', 'février': '02', 'fevrier': '02', 'mars': '03',
    'avril': '04', 'mai': '05', 'juin': '06', 'juillet': '07',
    'août': '08', 'aout': '08', 'septembre': '09', 'octobre': '10',
    'novembre': '11', 'décembre': '12', 'decembre': '12'
}

def normalize_french_date(date_str: str) -> Optional[str]:
    """
    Normalise une date française en format ISO (YYYY-MM-DD).
    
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
        # On utilise une fonction dédiée qui pourra être réutilisée
        date_norm = f"{year}-{month}-{day.zfill(2)}"
        if is_valid_date(date_norm):
            return date_norm
        return None
    except ValueError:
        return None

def is_valid_date(date_normalized: str) -> bool:
    """
    Vérifie que la date est valide (format YYYY-MM-DD).
    """
    if not date_normalized:
        return False
    try:
        year, month, day = map(int, date_normalized.split('-'))
        datetime(year, month, day)
        return True
    except (ValueError, TypeError):
        return False

def extract_date_from_text(text: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Extrait et normalise une date depuis un texte.
    
    Returns:
        Tuple (date_brute, date_normalisee)
    """
    # Pattern amélioré pour capturer les dates avec ou sans accents au format complet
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

def extract_location_from_text(text: str) -> Optional[str]:
    """
    Extrait le lieu (ville) généralement situé avant la date (ex: "Fait à Rabat, le ...").
    """
    if not text:
        return None
        
    # Pattern: "Fait à [Ville], le" ou "à [Ville], le"
    # On limite la ville à des caractères alphabétiques pour éviter de capturer trop de texte
    pattern = re.compile(
        r'(?:Fait\s+)?à\s+([A-Z][a-zA-Z\s\-]+?)(?:,\s+le|\s+le\s+\d)',
        re.IGNORECASE
    )
    
    match = pattern.search(text)
    if match:
        return match.group(1).strip()
        
    return None
