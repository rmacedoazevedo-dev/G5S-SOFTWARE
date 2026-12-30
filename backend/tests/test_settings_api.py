from pathlib import Path
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.services import settings_service


@pytest.fixture()
def settings_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_settings.db"
    settings_file = tmp_path / "g5s_settings.json"
    monkeypatch.setattr(settings_service, "SETTINGS_PATH", settings_file)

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
        yield c, tmp_path
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)


def test_shared_template_create_sync_and_export(settings_env) -> None:
    client, tmp_path = settings_env

    # Initially not configured
    r0 = client.get("/api/settings")
    assert r0.status_code == 200
    assert r0.json()["configured"] is False

    # Create starter .xlsx template file on simulated shared folder
    shared_xlsx = tmp_path / "servidor" / "templates-g5s.xlsx"
    r1 = client.post(
        "/api/settings/template",
        json={
            "template_file_path": str(shared_xlsx),
            "create_if_missing": True,
            "sync_now": True,
            "auto_sync_on_startup": True,
        },
    )
    assert r1.status_code == 200
    assert shared_xlsx.exists()
    body = r1.json()
    assert body["settings"]["configured"] is True
    assert body["settings"]["file_exists"] is True
    assert body["import_result"]["created"] >= 1

    # Add a new equipment via CRUD and export back to the shared .xlsx
    r_add = client.post(
        "/api/equipments",
        json={
            "nome": "Pasteurizador HTST",
            "aliases": ["Pasteurizador a Placas"],
            "categoria_setor": "Beneficiamento",
            "template_descricao": "Pasteurização em {{nome}} ({{capacidade}} {{unidade}}).",
        },
    )
    assert r_add.status_code == 201

    r_exp = client.post("/api/settings/template/export")
    assert r_exp.status_code == 200
    assert r_exp.json()["total_exported"] >= 2

    # Sync back from file cleanly
    r_sync = client.post("/api/settings/template/sync")
    assert r_sync.status_code == 200
    assert r_sync.json()["settings"]["needs_sync"] is False
