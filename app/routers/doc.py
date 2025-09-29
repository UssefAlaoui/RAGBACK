import re
import fitz  # PyMuPDF
import traceback
from fastapi import APIRouter, Query, HTTPException, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.user import User
from app.core.security import get_current_user

router = APIRouter()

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

    doc = fitz.open(file_path)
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

    if not results:
        return JSONResponse(
            status_code=404,
            content={"message": f"Référence {target_reference} non trouvée dans le document."}
        )

    return {
        "file": file_path,
        "reference": target_reference,
        "occurrences": results
    }

# === Extract References from PDF Pages ===
@router.post("/extract_all_references_page/")
async def extract_all_references_page(
    file_path: str = Query(..., description="Chemin vers le fichier PDF"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    REFERENCE_REGEX = r"\[\d{7}/\d{2}\]"
    try:
        doc = fitz.open(file_path)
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
            "file": file_path,
            "references": results
        }
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))