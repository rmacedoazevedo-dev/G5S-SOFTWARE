from fastapi import APIRouter, HTTPException, status

from app.schemas.sda import (
    SdaFillRequest,
    SdaFillResult,
    SdaOpenSessionRequest,
    SdaSelectorsConfig,
    SdaSessionStatus,
)
from app.services.sda_bot import (
    load_selectors_config,
    save_selectors_config,
    sda_session,
)

router = APIRouter(prefix="/api/sda", tags=["sda-automation"])


@router.get("/status", response_model=SdaSessionStatus)
async def get_sda_status() -> SdaSessionStatus:
    return await sda_session.get_status()


@router.get("/selectors", response_model=SdaSelectorsConfig)
def get_sda_selectors() -> SdaSelectorsConfig:
    return load_selectors_config()


@router.put("/selectors", response_model=SdaSelectorsConfig)
def update_sda_selectors(payload: SdaSelectorsConfig) -> SdaSelectorsConfig:
    return save_selectors_config(payload)


@router.post("/session/open", response_model=SdaSessionStatus)
async def open_sda_session(payload: SdaOpenSessionRequest) -> SdaSessionStatus:
    try:
        return await sda_session.open_session(payload)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


@router.post("/session/fill", response_model=SdaFillResult)
async def fill_sda_form(payload: SdaFillRequest) -> SdaFillResult:
    try:
        return await sda_session.run_fill(payload)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.post("/session/close", response_model=SdaSessionStatus)
async def close_sda_session() -> SdaSessionStatus:
    return await sda_session.close_session()


@router.post("/logs/clear", response_model=SdaSessionStatus)
async def clear_sda_logs() -> SdaSessionStatus:
    sda_session.clear_logs()
    return await sda_session.get_status()
