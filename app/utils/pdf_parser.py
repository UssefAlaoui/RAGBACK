import re
import fitz  # PyMuPDF
from typing import List, Tuple, Dict, Optional
from app.utils.date_normalizer import extract_date_from_text, extract_location_from_text

# ============================================================================
# PDF Parsing
# ============================================================================

def extract_text_pdf_clean(file_path: str) -> str:
    """
    Extrait le texte d'un PDF en filtrant les footers répétitifs.
    """
    # Patterns pour supprimer les footers
    footer_patterns = [
        r'^\d{1,3}\s+Discours\s+et\s+Messages.*',
        r'Discours\s+et\s+Messages\s+de\s+S\.?M\.?\s+.*',
        r'Discours\s+et\s+Messages\s+de\s+Sa\s+Majesté.*',
        r'Volume\s+[IVX]+.*',
        r'Volume\s+\d+.*',
        r'^\d{1,4}\s*-\s*\d{4}\s*-\s*\d{4}$',
        r'^\d{1,3}$',
        r'^\s*\d+\s*$',
        r'^\d{1,3}\s+-\s+\d{4}\s+-\s+\d{4}$',
    ]
    footer_regex = re.compile('|'.join(footer_patterns), re.IGNORECASE)

    try:
        doc = fitz.open(file_path)
    except Exception as e:
        print(f"Error opening PDF: {e}")
        return ""

    all_lines = []

    for page in doc:
        lines = page.get_text("text").splitlines()
        clean_lines = [
            l.strip() for l in lines
            if l.strip() and not footer_regex.match(l.strip())
        ]
        if clean_lines:
            all_lines.extend(clean_lines)

    doc.close()
    return "\n".join(all_lines)

# ============================================================================
# Discourse Detection
# ============================================================================

def detect_discourse_boundaries(text: str) -> List[Tuple[int, int]]:
    """
    Détecte les limites de début et de fin de chaque discours.
    Retourne une liste de tuples (start_index, end_index).
    """
    pattern = re.compile(
        r'(Message|Discours|Allocution|Lettre|Déclaration)\s+de\s+'
        r'(?:S\.?M\.?\s+(?:le\s+)?(?:Roi\s+)?(?:Mohammed\s+VI\s+)?|'
        r'Sa\s+Majest[eé]\s+(?:le\s+)?(?:Roi\s+)?(?:Mohammed\s+VI\s+)?)'
        r'.*?(?=\n|$)',
        re.IGNORECASE | re.MULTILINE | re.DOTALL
    )
    
    matches = list(pattern.finditer(text))
    if not matches:
        return []
        
    boundaries = []
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        boundaries.append((start, end))
        
    return boundaries

def extract_discourse_block(text: str, start: int, end: int) -> str:
    """Isole un discours du texte brut."""
    if start < 0 or end > len(text) or start >= end:
        return ""
    return text[start:end].strip()

def parse_discourse_header(text_block: str) -> Dict:
    """
    Extrait les métadonnées de base des premières lignes du discours.
    """
    if not text_block:
        return {}
        
    lines = text_block.split('\n')
    first_line = lines[0].strip()
    
    # Extraction du type (basique, basé sur le premier mot généralement)
    discourse_type_match = re.match(r'(Message|Discours|Allocution|Lettre|Déclaration)', first_line, re.IGNORECASE)
    discourse_type = discourse_type_match.group(1).title() if discourse_type_match else "Autre"
    
    # Titre: On prend la première ligne comme titre provisoire
    # Souvent le titre est le contexte entier de la première phrase
    title = first_line[:300]
    
    # Date et Lieu
    # On cherche dans les 10 premières lignes (le header)
    header_text = "\n".join(lines[:10])
    date_raw, date_normalized = extract_date_from_text(header_text)
    
    location = extract_location_from_text(header_text)
    
    # Si pas de location trouvé au début, on essaye à la fin (signature)
    if not location:
        footer_text = "\n".join(lines[-5:])
        location = extract_location_from_text(footer_text)
        
    return {
        "title": title,
        "discourse_type": discourse_type,
        "date_raw": date_raw,
        "date_normalized": date_normalized,
        "location": location
    }

def validate_metadata(metadata: Dict) -> bool:
    """Valide que les métadonnées essentielles sont présentes."""
    if not metadata.get("title"):
        return False
    # On peut être plus strict si nécessaire (ex: exiger une date)
    return True
