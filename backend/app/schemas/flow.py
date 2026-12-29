from typing import Any
from pydantic import BaseModel, Field


class EstabelecimentoOut(BaseModel):
    razao_social: str = ""
    cnpj: str = ""
    classificacao: str = ""
    capacidade_diaria_litros: float = 0
    responsavel_tecnico: str = ""


class FlowStepOut(BaseModel):
    ordem: int
    etapa_ids: list[str] = Field(default_factory=list)
    equipamento_ids: list[str] = Field(default_factory=list)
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
    descricao: str = ""
    flags: list[str] = Field(default_factory=list)
    extras: dict[str, Any] = Field(default_factory=dict)


class SectorGroupOut(BaseModel):
    setor: str
    etapas: list[FlowStepOut] = Field(default_factory=list)
    total_instancias: int = 0


class ProductFlowOut(BaseModel):
    id: str
    nome: str
    linha: str = ""
    etapas_agrupadas: list[FlowStepOut] = Field(default_factory=list)
    etapas_brutas: list[FlowStepOut] = Field(default_factory=list)
    por_setor: list[SectorGroupOut] = Field(default_factory=list)
    total_instancias: int = 0
    total_etapas_agrupadas: int = 0


class FlowWarningOut(BaseModel):
    level: str = "warning"  # info | warning | error
    code: str
    message: str


class ParsedFlowResponse(BaseModel):
    filename: str
    schema_version: str = "1.0"
    estabelecimento: EstabelecimentoOut
    produtos: list[ProductFlowOut] = Field(default_factory=list)
    setores_unicos: list[str] = Field(default_factory=list)
    total_equipamentos_brutos: int = 0
    total_etapas_agrupadas: int = 0
    warnings: list[FlowWarningOut] = Field(default_factory=list)
