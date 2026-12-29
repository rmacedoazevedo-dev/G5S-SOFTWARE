from pathlib import Path
import io
import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def client(tmp_path: Path):
    db_file = tmp_path / "test_g5s.db"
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


def test_equipment_crud_and_jinja_vars(client: TestClient) -> None:
    create_resp = client.post(
        "/api/equipments",
        json={
            "nome": "Queijomatic",
            "aliases": ["Queijomatic 01", "Tanque Coagulação Fechado"],
            "categoria_setor": "SETOR DE PRODUÇÃO DE QUEIJOS",
            "template_descricao": "{{quantidade}} equipamento(s) {{nome}} (TAG {{tag}}) com capacidade de {{capacidade}} {{unidade}}.",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["nome"] == "Queijomatic"
    assert sorted(created["template_variables"]) == ["capacidade", "nome", "quantidade", "tag", "unidade"]

    # Invalid Jinja2 syntax must be rejected
    bad_resp = client.post(
        "/api/equipments",
        json={
            "nome": "Invalido",
            "template_descricao": "Texto com {{variavel_quebrada",
        },
    )
    assert bad_resp.status_code == 422

    # List with search by alias
    list_resp = client.get("/api/equipments", params={"q": "Queijomatic 01"})
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    # Update
    eq_id = created["id"]
    upd_resp = client.put(
        f"/api/equipments/{eq_id}",
        json={"categoria_setor": "FABRICAÇÃO DE QUEIJOS"},
    )
    assert upd_resp.status_code == 200
    assert upd_resp.json()["categoria_setor"] == "FABRICAÇÃO DE QUEIJOS"

    # Delete
    del_resp = client.delete(f"/api/equipments/{eq_id}")
    assert del_resp.status_code == 204
    assert client.get(f"/api/equipments/{eq_id}").status_code == 404


def test_bulk_import_csv_and_xlsx(client: TestClient) -> None:
    csv_body = (
        "nome;aliases;categoria_setor;template_descricao\n"
        "Tanque de Salga;Tanques Variados - Tanque de Salga;CÂMARA FRIA DE SALGA;{{quantidade}} tanque(s) no setor {{setor}}.\n"
        "Drenoprensa;Drenoprensa 01;SETOR DE PRODUÇÃO DE QUEIJOS;Equipamento {{nome}}.\n"
    ).encode("utf-8-sig")

    resp = client.post(
        "/api/equipments/import",
        files={"file": ("biblioteca.csv", csv_body, "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["created"] == 2
    assert data["errors"] == []

    # Now update existing via XLSX + add a new one
    wb = Workbook()
    ws = wb.active
    ws.append(["nome", "aliases", "categoria_setor", "template_descricao"])
    ws.append(["Drenoprensa", "Drenoprensa 01; Drenoprensa 02", "QUEIJOS", "Atualizado {{tag}}"])
    ws.append(["Fechadora de Caixa", "Fechadora de caixa de papelão", "EXPEDIÇÃO", "Fechadora {{nome}}."])
    buf = io.BytesIO()
    wb.save(buf)

    resp_xlsx = client.post(
        "/api/equipments/import",
        files={
            "file": (
                "biblioteca.xlsx",
                buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert resp_xlsx.status_code == 200
    xlsx_data = resp_xlsx.json()
    assert xlsx_data["created"] == 1
    assert xlsx_data["updated"] == 1
    assert xlsx_data["errors"] == []


def test_upload_flow_endpoint(client: TestClient) -> None:
    fixture = Path(__file__).parent / "fixtures" / "fluxo-g5s-fluxo-mussarela.json"
    resp = client.post(
        "/api/flows/parse",
        files={"file": (fixture.name, fixture.read_bytes(), "application/json")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["estabelecimento"]["razao_social"] == "LATICÍNIOS MINAS COLONIAL LTDA"
    assert body["total_equipamentos_brutos"] == 52
