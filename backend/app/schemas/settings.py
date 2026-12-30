from typing import Literal
from pydantic import BaseModel, Field

from app.schemas.equipment import SpreadsheetImportResult


class AppSettingsData(BaseModel):
    configured: bool = False
    template_file_path: str = ""
    auto_sync_on_startup: bool = True
    last_synced_mtime: float = 0.0
    last_synced_at: str = ""


class AppSettingsOut(AppSettingsData):
    file_exists: bool = False
    file_name: str = ""
    current_file_mtime: float = 0.0
    needs_sync: bool = False
    error: str = ""


class SetTemplateRequest(BaseModel):
    template_file_path: str = Field(..., min_length=1, description="Caminho completo do arquivo .xlsx ou .csv no PC ou servidor")
    create_if_missing: bool = False
    sync_now: bool = True
    auto_sync_on_startup: bool = True


class SetTemplateResponse(BaseModel):
    settings: AppSettingsOut
    import_result: SpreadsheetImportResult | None = None


class BrowseDialogRequest(BaseModel):
    mode: Literal["open", "save"] = "open"
    default_filename: str = "template-equipamentos-g5s.xlsx"


class BrowseDialogResponse(BaseModel):
    selected_path: str = ""
    cancelled: bool = True
    supported: bool = True
    message: str = ""


class ExportTemplateResponse(BaseModel):
    saved_path: str
    total_exported: int
    settings: AppSettingsOut
