from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.settings import (
    AppSettingsOut,
    BrowseDialogRequest,
    BrowseDialogResponse,
    ExportTemplateResponse,
    SetTemplateRequest,
    SetTemplateResponse,
)
from app.services.settings_service import (
    create_starter_template_file,
    export_library_to_template_file,
    get_settings_status,
    load_settings,
    open_native_file_dialog,
    save_settings,
    sync_from_template_file,
)

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("", response_model=AppSettingsOut)
def get_settings() -> AppSettingsOut:
    return get_settings_status()


@router.post("/template/browse", response_model=BrowseDialogResponse)
def browse_template_file(payload: BrowseDialogRequest) -> BrowseDialogResponse:
    selected_path, supported, message = open_native_file_dialog(
        mode=payload.mode,
        default_filename=payload.default_filename,
    )
    return BrowseDialogResponse(
        selected_path=selected_path,
        cancelled=not bool(selected_path),
        supported=supported,
        message=message,
    )


@router.post("/template", response_model=SetTemplateResponse)
def set_template_file(
    payload: SetTemplateRequest,
    db: Session = Depends(get_db),
) -> SetTemplateResponse:
    raw_path = payload.template_file_path.strip().strip('"')
    p = Path(raw_path)
    lower = p.name.lower()
    if not (lower.endswith(".xlsx") or lower.endswith(".csv")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Escolha um arquivo com extensão .xlsx (Excel) ou .csv.",
        )

    if not p.exists():
        if payload.create_if_missing:
            try:
                create_starter_template_file(p)
            except Exception as exc:  # noqa: BLE001
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Não foi possível criar o arquivo em {raw_path}: {exc}",
                ) from exc
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f'Arquivo não encontrado: "{raw_path}". Verifique o caminho ou marque para criar um novo.',
            )

    current = load_settings()
    current.configured = True
    current.template_file_path = str(p)
    current.auto_sync_on_startup = payload.auto_sync_on_startup
    save_settings(current)

    import_result = None
    if payload.sync_now:
        try:
            settings_out, import_result = sync_from_template_file(db)
            return SetTemplateResponse(settings=settings_out, import_result=import_result)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Caminho salvo, mas erro ao importar o arquivo: {exc}",
            ) from exc

    return SetTemplateResponse(settings=get_settings_status(), import_result=None)


@router.post("/template/sync", response_model=SetTemplateResponse)
def sync_template_now(db: Session = Depends(get_db)) -> SetTemplateResponse:
    try:
        settings_out, import_result = sync_from_template_file(db)
        return SetTemplateResponse(settings=settings_out, import_result=import_result)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/template/export", response_model=ExportTemplateResponse)
def export_to_template_file(db: Session = Depends(get_db)) -> ExportTemplateResponse:
    try:
        saved_path, total, settings_out = export_library_to_template_file(db)
        return ExportTemplateResponse(
            saved_path=saved_path,
            total_exported=total,
            settings=settings_out,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_423_LOCKED, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/skip", response_model=AppSettingsOut)
def skip_initial_setup() -> AppSettingsOut:
    current = load_settings()
    current.configured = True
    save_settings(current)
    return get_settings_status()
