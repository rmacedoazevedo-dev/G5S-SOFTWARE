import json
from pathlib import Path

from app.services.json_parser import parse_g5s_flow_json

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "fluxo-g5s-fluxo-mussarela.json"


def test_parse_real_mussarela_fixture() -> None:
    payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    result = parse_g5s_flow_json(payload, filename=FIXTURE_PATH.name)

    assert result.estabelecimento.razao_social == "LATICÍNIOS MINAS COLONIAL LTDA"
    assert result.estabelecimento.responsavel_tecnico == "MAIARA POMUCENA PEREIRA"
    assert len(result.produtos) == 1

    prod = result.produtos[0]
    assert prod.nome == "G5S-FLUXO MUSSARELA"
    assert prod.total_instancias == 52
    assert len(prod.etapas_brutas) == 52
    # Consecutive repeated tanks/tables should collapse cleanly
    assert prod.total_etapas_agrupadas < 52

    # Check consecutive collapse counts from real Revit export
    salga = [e for e in prod.etapas_agrupadas if e.tag == "G2"]
    assert len(salga) == 1
    assert salga[0].quantidade == 12
    assert salga[0].familia == "Tanques Variados"
    assert salga[0].tipo_equipamento == "Tanque de Salga"

    escorrimento = [e for e in prod.etapas_agrupadas if e.tag == "S2"]
    assert len(escorrimento) == 1
    assert escorrimento[0].quantidade == 12

    resfriamento = [e for e in prod.etapas_agrupadas if e.tag == "S1"]
    assert len(resfriamento) == 1
    assert resfriamento[0].quantidade == 14

    # Placeholders like "(colocar capacidade)" should be flagged
    warning_codes = {w.code for w in result.warnings}
    assert "PLACEHOLDER_NO_NOME" in warning_codes
    assert "CAPACIDADE_VAZIA" in warning_codes
