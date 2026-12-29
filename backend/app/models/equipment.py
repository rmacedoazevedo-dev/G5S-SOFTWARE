from datetime import datetime, timezone
import json
from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Equipment(Base):
    """Equipamento padrão da biblioteca técnica da consultoria."""

    __tablename__ = "equipments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    nome: Mapped[str] = mapped_column(String(200), unique=True, nullable=False, index=True)
    aliases_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    categoria_setor: Mapped[str] = mapped_column(String(200), nullable=False, default="", index=True)
    template_descricao: Mapped[str] = mapped_column(Text, nullable=False, default="")
    notas: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    @property
    def aliases(self) -> list[str]:
        try:
            raw = json.loads(self.aliases_json or "[]")
            if isinstance(raw, list):
                return [str(x).strip() for x in raw if str(x).strip()]
        except ValueError:
            pass
        return []

    @aliases.setter
    def aliases(self, values: list[str]) -> None:
        cleaned = []
        seen: set[str] = set()
        for item in values:
            val = str(item).strip()
            key = val.casefold()
            if val and key not in seen:
                seen.add(key)
                cleaned.append(val)
        self.aliases_json = json.dumps(cleaned, ensure_ascii=False)
