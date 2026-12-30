from __future__ import annotations

import csv
from datetime import datetime, timezone
import io
import json
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import SETTINGS_PATH
from app.models.equipment import Equipment
from app.schemas.equipment import SpreadsheetImportResult
from app.schemas.settings import AppSettingsData, AppSettingsOut
from app.services.spreadsheet_import import (
    generate_csv_template,
    generate_xlsx_template,
    import_equipments_from_spreadsheet,
)

# Optional reference to active PyWebView window (registered by g5s_launcher.py)
_ACTIVE_WEBVIEW_WINDOW: Any = None


def set_active_webview_window(window: Any) -> None:
    global _ACTIVE_WEBVIEW_WINDOW
    _ACTIVE_WEBVIEW_WINDOW = window


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_settings(path: Path | None = None) -> AppSettingsData:
    target = path or SETTINGS_PATH
    if not target.exists():
        return AppSettingsData()
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
        return AppSettingsData.model_validate(raw)
    except Exception:  # noqa: BLE001
        return AppSettingsData()


def save_settings(data: AppSettingsData, path: Path | None = None) -> AppSettingsData:
    target = path or SETTINGS_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(data.model_dump(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return data


def get_settings_status(path: Path | None = None) -> AppSettingsOut:
    data = load_settings(path)
    file_exists = False
    file_name = ""
    current_mtime = 0.0
    needs_sync = False
    error = ""

    if data.template_file_path:
        p = Path(data.template_file_path)
        file_name = p.name
        try:
            if p.exists() and p.is_file():
                file_exists = True
                current_mtime = p.stat().st_mtime
                if current_mtime > data.last_synced_mtime + 0.001:
                    needs_sync = True
            else:
                error = "Arquivo não encontrado no caminho configurado (verifique se o servidor de rede está acessível)."
        except OSError as exc:
            error = f"Não foi possível acessar o arquivo: {exc}"

    return AppSettingsOut(
        **data.model_dump(),
        file_exists=file_exists,
        file_name=file_name,
        current_file_mtime=current_mtime,
        needs_sync=needs_sync,
        error=error,
    )


def create_starter_template_file(file_path: Path) -> None:
    lower = file_path.name.lower()
    file_path.parent.mkdir(parents=True, exist_ok=True)
    if lower.endswith(".xlsx"):
        content = generate_xlsx_template()
    elif lower.endswith(".csv"):
        content = generate_csv_template()
    else:
        raise ValueError("O arquivo de templates deve ter extensão .xlsx ou .csv.")
    file_path.write_bytes(content)


def sync_from_template_file(
    db: Session,
    settings_path: Path | None = None,
) -> tuple[AppSettingsOut, SpreadsheetImportResult]:
    data = load_settings(settings_path)
    if not data.template_file_path:
        raise ValueError("Nenhum arquivo de templates configurado.")

    p = Path(data.template_file_path)
    if not p.exists() or not p.is_file():
        raise FileNotFoundError(
            f'Arquivo não encontrado: "{data.template_file_path}". Verifique se o servidor/pasta está acessível.'
        )

    content = p.read_bytes()
    result = import_equipments_from_spreadsheet(
        db=db,
        filename=p.name,
        content=content,
        update_existing=True,
    )

    data.configured = True
    data.last_synced_mtime = p.stat().st_mtime
    data.last_synced_at = _utcnow_iso()
    save_settings(data, settings_path)

    return get_settings_status(settings_path), result


def export_library_to_template_file(
    db: Session,
    settings_path: Path | None = None,
) -> tuple[str, int, AppSettingsOut]:
    """Write all equipments from SQLite back into the configured .xlsx or .csv file."""
    data = load_settings(settings_path)
    if not data.template_file_path:
        raise ValueError("Nenhum arquivo de templates configurado.")

    p = Path(data.template_file_path)
    lower = p.name.lower()
    if not (lower.endswith(".xlsx") or lower.endswith(".csv")):
        raise ValueError("O arquivo de templates deve ter extensão .xlsx ou .csv.")

    items = list(db.execute(select(Equipment).order_by(Equipment.nome.asc())).scalars().all())
    p.parent.mkdir(parents=True, exist_ok=True)

    try:
        if lower.endswith(".xlsx"):
            wb = Workbook()
            ws = wb.active
            ws.title = "Equipamentos"
            ws.append(["nome", "aliases", "categoria_setor", "template_descricao", "notas"])
            for eq in items:
                ws.append(
                    [
                        eq.nome,
                        "; ".join(eq.aliases),
                        eq.categoria_setor,
                        eq.template_descricao,
                        eq.notas,
                    ]
                )
            buf = io.BytesIO()
            wb.save(buf)
            p.write_bytes(buf.getvalue())
        else:
            output = io.StringIO()
            writer = csv.writer(output, delimiter=";")
            writer.writerow(["nome", "aliases", "categoria_setor", "template_descricao", "notas"])
            for eq in items:
                writer.writerow(
                    [
                        eq.nome,
                        "; ".join(eq.aliases),
                        eq.categoria_setor,
                        eq.template_descricao,
                        eq.notas,
                    ]
                )
            p.write_bytes(output.getvalue().encode("utf-8-sig"))
    except PermissionError as exc:
        raise PermissionError(
            "Não foi possível gravar no arquivo. Verifique se ele está aberto no Microsoft Excel por outro colaborador ou se você tem permissão de escrita."
        ) from exc

    data.last_synced_mtime = p.stat().st_mtime
    data.last_synced_at = _utcnow_iso()
    save_settings(data, settings_path)
    return str(p), len(items), get_settings_status(settings_path)


def open_native_file_dialog(mode: str = "open", default_filename: str = "template-equipamentos-g5s.xlsx") -> tuple[str, bool, str]:
    """
    Open a native OS file picker dialog to obtain the real full path (including network shares).
    Returns: (selected_path, supported, message)
    """
    # 1. Preferred: active PyWebView native window dialog
    if _ACTIVE_WEBVIEW_WINDOW is not None:
        try:
            import webview

            if mode == "save":
                result = _ACTIVE_WEBVIEW_WINDOW.create_file_dialog(
                    webview.SAVE_DIALOG,
                    save_filename=default_filename,
                    file_types=("Planilha Excel (*.xlsx)", "CSV (*.csv)"),
                )
                if isinstance(result, str) and result.strip():
                    return result.strip(), True, ""
                if isinstance(result, (list, tuple)) and result:
                    return str(result[0]), True, ""
                return "", True, ""

            result = _ACTIVE_WEBVIEW_WINDOW.create_file_dialog(
                webview.OPEN_DIALOG,
                allow_multiple=False,
                file_types=("Planilhas (*.xlsx;*.csv)", "Todos os arquivos (*.*)"),
            )
            if isinstance(result, (list, tuple)) and result:
                return str(result[0]), True, ""
            return "", True, ""
        except Exception as exc:  # noqa: BLE001
            return "", False, f"Falha ao abrir seletor nativo: {exc}"

    # 2. Fallback: tkinter file dialog (works on Windows/macOS/Linux with display)
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        try:
            if mode == "save":
                selected = filedialog.asksaveasfilename(
                    title="Criar arquivo de templates de equipamentos",
                    defaultextension=".xlsx",
                    initialfile=default_filename,
                    filetypes=[("Planilha Excel", "*.xlsx"), ("CSV", "*.csv")],
                )
            else:
                selected = filedialog.askopenfilename(
                    title="Selecionar arquivo de templates de equipamentos",
                    filetypes=[("Planilhas", "*.xlsx *.csv"), ("Todos os arquivos", "*.*")],
                )
        finally:
            root.destroy()
        return str(selected or ""), True, ""
    except Exception:  # noqa: BLE001
        return "", False, "Seletor gráfico indisponível neste ambiente. Digite ou cole o caminho completo do arquivo (ex.: Z:\\G5S\\templates.xlsx)."
