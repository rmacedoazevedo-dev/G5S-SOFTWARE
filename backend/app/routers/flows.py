import json
from typing import Any

from fastapi import APIRouter, File, HTTPException, UploadFile, status

from app.schemas.flow import ParsedFlowResponse
from app.services.json_parser import parse_g5s_flow_json

router = APIRouter(prefix="/api/flows", tags=["flows"])


@router.post("/parse", response_model=ParsedFlowResponse)
async def parse_uploaded_flow(file: UploadFile = File(...)) -> ParsedFlowResponse:
    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Arquivo JSON vazio.")

    try:
        text = raw_bytes.decode("utf-8-sig")
        payload = json.loads(text)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Arquivo JSON inválido: {exc}",
        ) from exc

    try:
        return parse_g5s_flow_json(payload, filename=file.filename or "fluxo.json")
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.post("/parse-raw", response_model=ParsedFlowResponse)
def parse_raw_flow(payload: dict[str, Any]) -> ParsedFlowResponse:
    try:
        return parse_g5s_flow_json(payload, filename="json-colado.json")
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
