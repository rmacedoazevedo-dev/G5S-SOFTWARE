import io
import json
from pathlib import Path

from docx import Document
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "fluxo-g5s-fluxo-mussarela.json"


@pytest.fixture()
def client(tmp_path: Path):
    db_file = tmp_path / "test_memorial.db"
    test_engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)


def test_memorial_matching_missing_vars_and_docx_export(client: TestClient) -> None:
    # Seed 3 library equipments: 1 exact base match, 1 alias match with missing var, 1 similar
    r1 = client.post(
        "/api/equipments",
        json={
            "nome": "Queijomatic",
            "aliases": [],
            "categoria_setor": "SETOR DE PRODUÇÃO DE QUEIJOS",
            "template_descricao": "Coagulação em {{quantidade}} unidade(s) de {{nome}} ({{tag}}) no setor {{setor}}.",
        },
    )
    assert r1.status_code == 201

    r2 = client.post(
        "/api/equipments",
        json={
            "nome": "Tanque de Salga",
            "aliases": ["Tanques Variados - Tanque de Salga"],
            "categoria_setor": "CÂMARA FRIA DE SALGA",
            "template_descricao": "Salga realizada em {{quantidade}} tanque(s) ({{tag}}), capacidade de {{capacidade}} {{unidade}}.",
        },
    )
    assert r2.status_code == 201
    salga_id = r2.json()["id"]

    r3 = client.post(
        "/api/equipments",
        json={
            "nome": "Fechadora de Caixas Automática",
            "aliases": [],
            "categoria_setor": "EXPEDIÇÃO",
            "template_descricao": "Fechamento final em {{nome}}.",
        },
    )
    assert r3.status_code == 201

    # Parse real Mussarela JSON
    parse_resp = client.post(
        "/api/flows/parse",
        files={"file": (FIXTURE_PATH.name, FIXTURE_PATH.read_bytes(), "application/json")},
    )
    assert parse_resp.status_code == 200
    parsed = parse_resp.json()
    prod = parsed["produtos"][0]

    # Run match
    match_resp = client.post(
        "/api/memorial/match",
        json={
            "estabelecimento": parsed["estabelecimento"],
            "produtos": [
                {
                    "id": prod["id"],
                    "nome": prod["nome"],
                    "linha": prod["linha"],
                    "source_filename": parsed["filename"],
                    "etapas": prod["etapas_agrupadas"],
                }
            ],
            "overrides": {},
        },
    )
    assert match_resp.status_code == 200
    data = match_resp.json()
    steps = data["produtos"][0]["steps"]

    # Step 1 (Queijomatic 01) should match Queijomatic cleanly with no missing vars
    step_qm = next(s for s in steps if s["tag"] == "R1")
    assert step_qm["match_status"] == "matched"
    assert "Queijomatic" in step_qm["rendered_text"]

    # Step G2 (12x Tanque de Salga) should match via alias and flag missing capacidade + unidade
    step_salga = next(s for s in steps if s["tag"] == "G2")
    assert step_salga["match_status"] == "missing_vars"
    assert step_salga["quantidade"] == 12
    assert set(step_salga["missing_variables"]) == {"capacidade", "unidade"}

    # Step M4 (Fechadora de caixa de papelão) should get similarity suggestion
    step_fech = next(s for s in steps if s["tag"] == "M4")
    assert step_fech["match_status"] == "suggested"
    assert len(step_fech["suggestions"]) >= 1

    # Now re-run with filled variables for G2 and verify missing_vars disappears
    match_resp2 = client.post(
        "/api/memorial/match",
        json={
            "estabelecimento": parsed["estabelecimento"],
            "produtos": [
                {
                    "id": prod["id"],
                    "nome": prod["nome"],
                    "linha": prod["linha"],
                    "source_filename": parsed["filename"],
                    "etapas": prod["etapas_agrupadas"],
                }
            ],
            "overrides": {
                step_salga["step_key"]: {
                    "equipment_id": salga_id,
                    "variables": {"capacidade": "2.000", "unidade": "L"},
                }
            },
        },
    )
    assert match_resp2.status_code == 200
    step_salga_fixed = next(
        s for s in match_resp2.json()["produtos"][0]["steps"] if s["tag"] == "G2"
    )
    assert step_salga_fixed["match_status"] == "matched"
    assert "12 tanque(s) (G2), capacidade de 2.000 L." in step_salga_fixed["rendered_text"]

    # Export multi-product .docx
    docx_resp = client.post(
        "/api/memorial/export.docx",
        json={
            "titulo": "Memorial Técnico de Descrição de Fluxos de Produção",
            "estabelecimento": parsed["estabelecimento"],
            "produtos": [
                {
                    "nome": "Queijo Muçarela",
                    "etapas": [
                        {
                            "ordem": 1,
                            "tag": "R1",
                            "nome": "Queijomatic 01",
                            "setor": "SETOR DE PRODUÇÃO DE QUEIJOS",
                            "quantidade": 1,
                            "texto": step_qm["rendered_text"],
                        },
                        {
                            "ordem": 2,
                            "tag": "G2",
                            "nome": "Tanque de Salga",
                            "setor": "CÂMARA FRIA DE SALGA",
                            "quantidade": 12,
                            "capacidade": "2.000",
                            "unidade": "L",
                            "texto": step_salga_fixed["rendered_text"],
                        },
                    ],
                },
                {
                    "nome": "Queijo Prato",
                    "etapas": [
                        {
                            "ordem": 1,
                            "tag": "R1",
                            "nome": "Queijomatic 01",
                            "setor": "SETOR DE PRODUÇÃO DE QUEIJOS",
                            "quantidade": 1,
                            "texto": "Etapa inicial do Queijo Prato.",
                        }
                    ],
                },
            ],
        },
    )
    assert docx_resp.status_code == 200
    assert "wordprocessingml" in docx_resp.headers["content-type"]

    # Open generated .docx and verify contents, embedded G5S logo, and signature block
    doc = Document(io.BytesIO(docx_resp.content))
    full_text = "\n".join(p.text for p in doc.paragraphs)
    tables_text = "\n".join(
        cell.text for t in doc.tables for row in t.rows for cell in row.cells
    )
    assert len(doc.inline_shapes) >= 1  # Embedded G5S logo
    assert "LATICÍNIOS MINAS COLONIAL LTDA" in tables_text
    assert "G5S Projetos e Consultoria LTDA" in tables_text
    assert "1. FLUXO DE PRODUÇÃO — QUEIJO MUÇARELA" in full_text
    assert "2. FLUXO DE PRODUÇÃO — QUEIJO PRATO" in full_text
    assert "12 tanque(s) (G2), capacidade de 2.000 L." in full_text
