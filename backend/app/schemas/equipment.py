from datetime import datetime
from jinja2 import TemplateSyntaxError, meta
from jinja2.sandbox import SandboxedEnvironment
from pydantic import BaseModel, Field, field_validator

_JINJA_ENV = SandboxedEnvironment()


def extract_template_variables(template_text: str) -> tuple[list[str], str | None]:
    """Extract undeclared Jinja2 variable names and return any syntax error."""
    if not template_text.strip():
        return [], None
    try:
        ast = _JINJA_ENV.parse(template_text)
        vars_found = sorted(meta.find_undeclared_variables(ast))
        return vars_found, None
    except TemplateSyntaxError as exc:
        return [], f"Erro de sintaxe Jinja2 na linha {exc.lineno}: {exc.message}"


class EquipmentBase(BaseModel):
    nome: str = Field(..., min_length=1, max_length=200, description="Nome/chave de referência do equipamento")
    aliases: list[str] = Field(default_factory=list, description="Sinônimos/nomes alternativos no JSON do G5S Tools")
    categoria_setor: str = Field(default="", max_length=200, description="Categoria ou setor padrão")
    template_descricao: str = Field(
        default="",
        description="Template de descrição técnica com suporte a variáveis Jinja2 (ex.: {{capacidade}}, {{setor}}, {{quantidade}})",
    )
    notas: str = Field(default="", description="Observações internas para a equipe")

    @field_validator("nome")
    @classmethod
    def clean_nome(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("O nome do equipamento é obrigatório.")
        return cleaned

    @field_validator("aliases")
    @classmethod
    def clean_aliases(cls, values: list[str]) -> list[str]:
        out: list[str] = []
        seen: set[str] = set()
        for item in values:
            val = item.strip()
            if val and val.casefold() not in seen:
                seen.add(val.casefold())
                out.append(val)
        return out

    @field_validator("template_descricao")
    @classmethod
    def validate_jinja_syntax(cls, value: str) -> str:
        _, err = extract_template_variables(value)
        if err:
            raise ValueError(err)
        return value


class EquipmentCreate(EquipmentBase):
    pass


class EquipmentUpdate(BaseModel):
    nome: str | None = Field(default=None, min_length=1, max_length=200)
    aliases: list[str] | None = None
    categoria_setor: str | None = Field(default=None, max_length=200)
    template_descricao: str | None = None
    notas: str | None = None

    @field_validator("nome")
    @classmethod
    def clean_nome(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("O nome do equipamento não pode ficar vazio.")
        return cleaned

    @field_validator("template_descricao")
    @classmethod
    def validate_jinja_syntax(cls, value: str | None) -> str | None:
        if value is None:
            return None
        _, err = extract_template_variables(value)
        if err:
            raise ValueError(err)
        return value


class EquipmentOut(EquipmentBase):
    id: int
    template_variables: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class SpreadsheetImportError(BaseModel):
    row: int
    message: str


class SpreadsheetImportResult(BaseModel):
    filename: str
    total_rows: int
    created: int
    updated: int
    skipped: int
    errors: list[SpreadsheetImportError] = Field(default_factory=list)
