from pathlib import Path
from typing import Any
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.flow import EstabelecimentoOut
from app.schemas.sda import (
    SdaFillProductInput,
    SdaFillRequest,
    SdaFillStepInput,
)
from app.services.sda_bot import (
    SdaAutomationSession,
    load_selectors_config,
    save_selectors_config,
)


class _FakeLocator:
    def __init__(self, selector: str, store: dict[str, dict[str, Any]], exists: bool) -> None:
        self._selector = selector
        self._store = store
        self._exists = exists

    @property
    def first(self) -> "_FakeLocator":
        return self

    async def count(self) -> int:
        return 1 if self._exists else 0

    async def wait_for(self, state: str = "visible", timeout: int = 1000) -> None:
        if not self._exists:
            raise TimeoutError("not visible")

    async def fill(self, value: str) -> None:
        self._store.setdefault(self._selector, {})["value"] = value

    async def evaluate(self, _script: str, arg: Any = None) -> None:
        self._store.setdefault(self._selector, {})["eval_arg"] = arg


class _FakePage:
    def __init__(self, available_selectors: set[str]) -> None:
        self.url = "https://sdadigital.agricultura.gov.br/processo/fluxo"
        self.available_selectors = available_selectors
        self.interactions: dict[str, dict[str, Any]] = {}

    def is_closed(self) -> bool:
        return False

    async def title(self) -> str:
        return "SDA Digital - Formulário de Fluxo"

    def locator(self, selector: str) -> _FakeLocator:
        return _FakeLocator(selector, self.interactions, selector in self.available_selectors)


@pytest.mark.anyio
async def test_sda_dry_run_and_live_fill(tmp_path: Path) -> None:
    selectors_file = tmp_path / "sda_selectors.json"
    cfg = load_selectors_config()
    save_selectors_config(cfg, path=selectors_file)

    fake_page = _FakePage(
        available_selectors={
            "input[name*='razao' i]",
            "textarea[name*='fluxo' i]",
        }
    )

    session = SdaAutomationSession(selectors_path=selectors_file)
    session.attach_page_for_testing(fake_page, mode="cdp")

    req = SdaFillRequest(
        estabelecimento=EstabelecimentoOut(
            razao_social="LATICÍNIOS MINAS COLONIAL LTDA",
            responsavel_tecnico="MAIARA POMUCENA PEREIRA",
        ),
        produtos=[
            SdaFillProductInput(
                nome="Queijo Muçarela",
                etapas=[
                    SdaFillStepInput(
                        ordem=1,
                        tag="R1",
                        nome="Queijomatic 01",
                        setor="SETOR DE PRODUÇÃO DE QUEIJOS",
                        quantidade=1,
                        texto="Coagulação realizada em Queijomatic 01.",
                    )
                ],
            )
        ],
        dry_run=True,
    )

    # Dry Run must highlight matched fields WITHOUT filling values
    dry_result = await session.run_fill(req)
    assert dry_result.dry_run is True
    assert dry_result.filled_or_highlighted == 2
    assert dry_result.missing_selectors >= 1
    assert "value" not in fake_page.interactions["input[name*='razao' i]"]
    assert "value" not in fake_page.interactions["textarea[name*='fluxo' i]"]

    # Live Fill (still never submits) fills matched fields
    req.dry_run = False
    live_result = await session.run_fill(req)
    assert live_result.dry_run is False
    assert live_result.filled_or_highlighted == 2
    assert (
        fake_page.interactions["input[name*='razao' i]"]["value"]
        == "LATICÍNIOS MINAS COLONIAL LTDA"
    )
    assert (
        "Coagulação realizada em Queijomatic 01."
        in fake_page.interactions["textarea[name*='fluxo' i]"]["value"]
    )


def test_sda_selectors_api_roundtrip() -> None:
    with TestClient(app) as client:
        resp = client.get("/api/sda/selectors")
        assert resp.status_code == 200
        data = resp.json()
        assert data["safety"]["never_auto_login"] is True
        assert data["safety"]["never_auto_submit"] is True
        assert "produto.descricao_fluxo" in data["fields"]

        status_resp = client.get("/api/sda/status")
        assert status_resp.status_code == 200
        assert status_resp.json()["playwright_installed"] is True
