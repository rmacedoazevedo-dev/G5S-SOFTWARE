from typing import Any
from pydantic import BaseModel, Field

from app.schemas.flow import EstabelecimentoOut, FlowStepOut


class ProductInput(BaseModel):
    id: str
    nome: str
    linha: str = ""
    source_filename: str = ""
    etapas: list[FlowStepOut] = Field(default_factory=list)


class StepOverride(BaseModel):
    equipment_id: int | None = None
    variables: dict[str, str] = Field(default_factory=dict)
    custom_text: str | None = None


class MemorialMatchRequest(BaseModel):
    estabelecimento: EstabelecimentoOut = Field(default_factory=EstabelecimentoOut)
    produtos: list[ProductInput] = Field(default_factory=list)
    overrides: dict[str, StepOverride] = Field(default_factory=dict)


class MatchCandidate(BaseModel):
    equipment_id: int
    nome: str
    categoria_setor: str = ""
    score: float
    match_type: str  # exact | alias | similarity | manual


class MatchedStepOut(BaseModel):
    step_key: str
    ordem: int
    tag: str = ""
    nome: str
    familia: str = ""
    tipo_equipamento: str = ""
    setor: str = ""
    quantidade: int = 1
    capacidade: str = ""
    unidade: str = ""
    material: str = ""
    parametros: str = ""
    flags: list[str] = Field(default_factory=list)

    match_status: str  # matched | missing_vars | suggested | unmatched
    matched_equipment_id: int | None = None
    matched_equipment_name: str = ""
    match_type: str = ""  # manual | exact | alias | similarity | none
    match_score: float = 0.0
    suggestions: list[MatchCandidate] = Field(default_factory=list)

    template_variables: list[str] = Field(default_factory=list)
    missing_variables: list[str] = Field(default_factory=list)
    resolved_variables: dict[str, Any] = Field(default_factory=dict)
    rendered_text: str = ""
    is_custom_text: bool = False


class MatchedProductOut(BaseModel):
    product_id: str
    nome: str
    linha: str = ""
    source_filename: str = ""
    steps: list[MatchedStepOut] = Field(default_factory=list)
    matched_ok: int = 0
    missing_vars: int = 0
    suggested: int = 0
    unmatched: int = 0


class MemorialSummaryOut(BaseModel):
    total_products: int = 0
    total_steps: int = 0
    matched_ok: int = 0
    missing_vars: int = 0
    suggested: int = 0
    unmatched: int = 0


class MemorialMatchResponse(BaseModel):
    estabelecimento: EstabelecimentoOut
    produtos: list[MatchedProductOut] = Field(default_factory=list)
    summary: MemorialSummaryOut


class DocxStepInput(BaseModel):
    ordem: int
    tag: str = ""
    nome: str
    setor: str = ""
    quantidade: int = 1
    capacidade: str = ""
    unidade: str = ""
    texto: str = ""


class DocxProductInput(BaseModel):
    nome: str
    linha: str = ""
    etapas: list[DocxStepInput] = Field(default_factory=list)


class DocxExportRequest(BaseModel):
    titulo: str = "Memorial Técnico de Descrição de Fluxos de Produção"
    estabelecimento: EstabelecimentoOut = Field(default_factory=EstabelecimentoOut)
    produtos: list[DocxProductInput] = Field(default_factory=list)
    incluir_tabela_equipamentos: bool = True
