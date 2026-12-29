from typing import Literal
from pydantic import BaseModel, Field

from app.schemas.flow import EstabelecimentoOut


class SdaSelectorFieldConfig(BaseModel):
    label: str
    field_type: Literal["input", "textarea", "contenteditable", "button"] = "textarea"
    optional: bool = True
    selectors: list[str] = Field(default_factory=list)


class SdaSafetyConfig(BaseModel):
    never_auto_login: bool = True
    never_auto_submit: bool = True
    note: str = ""


class SdaSelectorsConfig(BaseModel):
    schema_version: str = "1.0"
    portal_url: str = "https://sdadigital.agricultura.gov.br/"
    url_filter_hint: str = "agricultura.gov.br"
    default_timeout_ms: int = Field(default=5000, ge=500, le=60000)
    safety: SdaSafetyConfig = Field(default_factory=SdaSafetyConfig)
    fields: dict[str, SdaSelectorFieldConfig] = Field(default_factory=dict)


class SdaOpenSessionRequest(BaseModel):
    mode: Literal["headed", "cdp"] = "headed"
    portal_url: str | None = None
    cdp_url: str = "http://127.0.0.1:9222"
    url_filter: str | None = None


class SdaFillStepInput(BaseModel):
    ordem: int
    tag: str = ""
    nome: str
    setor: str = ""
    quantidade: int = 1
    capacidade: str = ""
    unidade: str = ""
    texto: str = ""


class SdaFillProductInput(BaseModel):
    nome: str
    linha: str = ""
    etapas: list[SdaFillStepInput] = Field(default_factory=list)


class SdaFillRequest(BaseModel):
    estabelecimento: EstabelecimentoOut = Field(default_factory=EstabelecimentoOut)
    produtos: list[SdaFillProductInput] = Field(default_factory=list)
    dry_run: bool = True
    selected_field_keys: list[str] | None = None


class SdaLogEntry(BaseModel):
    timestamp: str
    level: Literal["info", "success", "dry_run", "warning", "error"]
    field_key: str = ""
    selector_used: str = ""
    message: str
    preview: str = ""


class SdaFillResult(BaseModel):
    dry_run: bool
    total_attempted: int
    filled_or_highlighted: int
    missing_selectors: int
    errors: int
    logs: list[SdaLogEntry] = Field(default_factory=list)


class SdaSessionStatus(BaseModel):
    state: Literal["idle", "waiting_login", "running", "completed", "error"] = "idle"
    mode: Literal["headed", "cdp"] | None = None
    playwright_installed: bool = True
    connected: bool = False
    current_url: str = ""
    page_title: str = ""
    last_error: str = ""
    logs: list[SdaLogEntry] = Field(default_factory=list)
