import re
from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.memorial import (
    DocxExportRequest,
    MemorialMatchRequest,
    MemorialMatchResponse,
)
from app.services.docx_generator import generate_memorial_docx
from app.services.matcher import match_memorial

router = APIRouter(prefix="/api/memorial", tags=["memorial"])


@router.post("/match", response_model=MemorialMatchResponse)
def run_memorial_match(
    payload: MemorialMatchRequest,
    db: Session = Depends(get_db),
) -> MemorialMatchResponse:
    return match_memorial(db=db, request=payload)


@router.post("/export.docx")
def export_memorial_docx(payload: DocxExportRequest) -> Response:
    content = generate_memorial_docx(payload)
    base_name = payload.estabelecimento.razao_social or "memorial-fluxos-g5s"
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", base_name).strip("-").lower() or "memorial-g5s"
    filename = f"memorial-{slug[:60]}.docx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
