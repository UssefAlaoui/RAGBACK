import re
import fitz  # PyMuPDF
import traceback
import os
import uuid
from urllib.parse import unquote
from pathlib import Path
from fastapi import APIRouter, Query, HTTPException, Depends, Body
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.user import User
from app.core.security import get_current_user

router = APIRouter()

def normalize_file_path(file_path: str) -> str:
    """
    Normalise un chemin de fichier pour qu'il fonctionne sur Windows et Linux.

    Args:
        file_path: Chemin d'origine (peut être URL-encodé ou avec file:///)

    Returns:
        str: Chemin absolu normalisé

    Raises:
        HTTPException: Si le fichier n'existe pas ou le chemin est invalide
    """
    try:
        # 1. Décoder les caractères URL-encodés (ex: %20 -> espace)
        decoded_path = unquote(file_path)

        # 2. Supprimer le préfixe file:/// si présent
        if decoded_path.startswith('file:///'):
            decoded_path = decoded_path[8:]  # Supprimer 'file:///'
        elif decoded_path.startswith('file://'):
            decoded_path = decoded_path[7:]  # Supprimer 'file://'

        # 3. Convertir en Path object pour une meilleure gestion cross-platform
        path = Path(decoded_path)

        # 4. Convertir en chemin absolu
        if not path.is_absolute():
            # Si c'est relatif, le rendre absolu depuis le répertoire de travail
            path = Path.cwd() / path

        # 5. Normaliser le chemin (résoudre les .. et .)
        normalized_path = str(path.resolve())

        # 6. Vérifier que le fichier existe
        if not os.path.exists(normalized_path):
            raise HTTPException(
                status_code=404,
                detail=f"Fichier non trouvé: {normalized_path}"
            )

        # 7. Vérifier que c'est bien un fichier (pas un dossier)
        if not os.path.isfile(normalized_path):
            raise HTTPException(
                status_code=400,
                detail=f"Le chemin ne pointe pas vers un fichier: {normalized_path}"
            )

        # 8. Vérifier l'extension PDF
        if not normalized_path.lower().endswith('.pdf'):
            raise HTTPException(
                status_code=400,
                detail=f"Le fichier n'est pas un PDF: {normalized_path}"
            )

        return normalized_path

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Chemin de fichier invalide: {str(e)}"
        )


def ensure_output_directory(output_path: str) -> None:
    """
    S'assure que le dossier de sortie existe, le crée si nécessaire.

    Args:
        output_path: Chemin complet du fichier de sortie
    """
    output_dir = os.path.dirname(output_path)
    os.makedirs(output_dir, exist_ok=True)


def normalize_output_filename(filename: str) -> str:
    """
    Normalise le nom du fichier de sortie.

    Args:
        filename: Nom du fichier (peut inclure ou non l'extension .pdf)

    Returns:
        str: Nom du fichier normalisé avec extension .pdf
    """
    if not filename:
        return None

    # Supprimer l'extension si présente
    name = Path(filename).stem

    # Nettoyer le nom (supprimer les caractères invalides pour un nom de fichier)
    import re
    name = re.sub(r'[<>:"/\\|?*]', '_', name)

    # S'assurer que le nom n'est pas vide
    if not name.strip():
        return None

    return f"{name}.pdf"

def normalize_output_directory(output_dir: str, fallback_dir: str) -> str:
    """
    Normalise le dossier de sortie.

    Args:
        output_dir: Dossier de sortie fourni (optionnel)
        fallback_dir: Dossier de fallback si output_dir n'est pas fourni

    Returns:
        str: Chemin absolu du dossier de sortie
    """
    if not output_dir:
        return fallback_dir

    # Normaliser le chemin du dossier
    path = Path(output_dir)

    # Si c'est relatif, le rendre absolu depuis le répertoire de travail
    if not path.is_absolute():
        path = Path.cwd() / path

    # Créer le dossier s'il n'existe pas
    path.mkdir(parents=True, exist_ok=True)

    return str(path.resolve())

@router.post("/extract_reference/")
async def extract_reference(
    file_path: str = Query(..., description="Chemin vers le fichier PDF"),
    target_reference: str = Query(..., description="Référence à chercher"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    REFERENCE_REGEX = r"\[\d{7}/\d{2}\]"

    if not re.fullmatch(REFERENCE_REGEX, target_reference):
        return JSONResponse(
            status_code=400,
            content={"error": f"La référence ne respecte pas le format {target_reference}"}
        )

    try:
        # Normaliser et valider le chemin du fichier
        normalized_file_path = normalize_file_path(file_path)

        doc = fitz.open(normalized_file_path)
        results = []

        for page_num, page in enumerate(doc, start=1):
            text = page.get_text("text")
            matches = list(re.finditer(REFERENCE_REGEX, text))
            target_index = None
            for i, match in enumerate(matches):
                if match.group() == target_reference:
                    target_index = i
                    break

            if target_index is not None and target_index > 0:
                prev_match = matches[target_index - 1]
                target_match = matches[target_index]
                text_between = text[prev_match.end():target_match.start()].strip()
                line_count = len([line for line in text_between.splitlines() if line.strip() != ""])

                results.append({
                    "reference": target_reference,
                    "page": page_num,
                    "text": text_between,
                    "line_count": line_count
                })

            # Optional: stop after finding the first match
            if target_index is not None:
                break

        doc.close()

        if not results:
            return JSONResponse(
                status_code=404,
                content={"message": f"Référence {target_reference} non trouvée dans le document."}
            )

        return {
            "file": normalized_file_path,
            "reference": target_reference,
            "occurrences": results
        }

    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

# === Extract References from PDF Pages ===
@router.post("/extract_all_references_page/")
async def extract_all_references_page(
    file_path: str = Query(..., description="Chemin vers le fichier PDF"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    REFERENCE_REGEX = r"\[\d{7}/\d{2}\]"
    try:
        # Normaliser et valider le chemin du fichier
        normalized_file_path = normalize_file_path(file_path)

        doc = fitz.open(normalized_file_path)
        results = []
        for page_num, page in enumerate(doc, start=1):
            text = page.get_text("text")
            matches = re.finditer(REFERENCE_REGEX, text)
            for match in matches:
                results.append({
                    "reference": match.group(),
                    "page": page_num
                })

        doc.close()  # Fermer le document

        if not results:
            return JSONResponse(
                status_code=404,
                content={"message": "Aucune référence trouvée dans le document."}
            )
        return {
            "file": normalized_file_path,
            "references": results
        }
    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

from pydantic import BaseModel, Field
from typing import List

class PDFPageExtraction(BaseModel):
    file_path: str = Field(..., description="Chemin vers le fichier PDF")
    page_number: int = Field(..., description="Numéro de la page à extraire (1-indexed)", ge=1)

class ExtractPagesRequest(BaseModel):
    files: List[PDFPageExtraction] = Field(..., description="Liste des fichiers et pages à extraire")
    output_filename: str = Field(..., description="Nom du fichier PDF de sortie")
    output_dir: str = Field(..., description="Dossier de destination")

@router.post("/extract_pages/")
async def extract_pages(
    request: ExtractPagesRequest = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Extrait la première page et une page spécifique de plusieurs fichiers PDF
    pour créer un nouveau PDF consolidé.

    Args:
        request: Objet contenant:
            - files: Liste de fichiers PDF avec leurs pages à extraire
            - output_filename: Nom du fichier PDF de sortie
            - output_dir: Dossier de destination

    Returns:
        dict: Informations sur le nouveau fichier créé
    """
    try:
        # Vérifier qu'il y a au moins un fichier
        if not request.files or len(request.files) == 0:
            raise HTTPException(
                status_code=400,
                detail="Aucun fichier spécifié"
            )

        # Créer un nouveau document PDF pour le résultat final
        new_doc = fitz.open()
        
        extraction_details = []
        total_pages_added = 0

        # Traiter chaque fichier PDF
        for idx, file_info in enumerate(request.files, 1):
            try:
                # Normaliser et valider le chemin du fichier
                normalized_file_path = normalize_file_path(file_info.file_path)

                # Ouvrir le document PDF
                doc = fitz.open(normalized_file_path)
                total_pages = len(doc)

                # Valider le numéro de page spécifique
                if file_info.page_number < 1 or file_info.page_number > total_pages:
                    doc.close()
                    raise HTTPException(
                        status_code=400,
                        detail=f"Fichier {idx} ({os.path.basename(normalized_file_path)}): "
                               f"Numéro de page invalide ({file_info.page_number}). "
                               f"Le document contient {total_pages} pages (1-{total_pages})"
                    )

                pages_extracted = []
                
                # Extraire la première page (index 0)
                new_doc.insert_pdf(doc, from_page=0, to_page=0)
                pages_extracted.append(1)
                total_pages_added += 1

                # Extraire la page spécifique si elle est différente de la page 1
                specified_page_index = file_info.page_number - 1
                if file_info.page_number > 1:
                    new_doc.insert_pdf(doc, from_page=specified_page_index, to_page=specified_page_index)
                    pages_extracted.append(file_info.page_number)
                    total_pages_added += 1

                # Fermer le document
                doc.close()

                extraction_details.append({
                    "file": normalized_file_path,
                    "filename": os.path.basename(normalized_file_path),
                    "total_pages": total_pages,
                    "pages_extracted": pages_extracted,
                    "page_count": len(pages_extracted)
                })

            except HTTPException:
                raise
            except Exception as e:
                raise HTTPException(
                    status_code=500,
                    detail=f"Erreur lors du traitement du fichier {idx} ({file_info.file_path}): {str(e)}"
                )

        # Normaliser le nom du fichier de sortie
        final_filename = normalize_output_filename(request.output_filename)
        if not final_filename:
            # Fallback si le nom fourni est invalide
            unique_id = str(uuid.uuid4())[:8]
            final_filename = f"extracted_{unique_id}.pdf"

        # Normaliser le dossier de sortie
        final_output_dir = normalize_output_directory(request.output_dir, os.getcwd())

        # Chemin complet du fichier de sortie
        new_file_path = os.path.join(final_output_dir, final_filename)

        # S'assurer que le dossier de sortie existe
        ensure_output_directory(new_file_path)

        # Sauvegarder le nouveau PDF
        new_doc.save(new_file_path)
        new_doc.close()

        return {
            "message": "Nouveau PDF créé avec succès",
            "files_processed": len(request.files),
            "extraction_details": extraction_details,
            "new_file_path": new_file_path,
            "output_filename": final_filename,
            "output_directory": final_output_dir,
            "total_pages_extracted": total_pages_added
        }

    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Erreur lors de l'extraction: {str(e)}")