from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import CORS_ORIGINS, DB_PATH, FRONTEND_DIST_DIR
from app.database import SessionLocal, init_db
from app.routers import equipments, flows, memorial, sda_automation, settings
from app.services.settings_service import get_settings_status, sync_from_template_file


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    # Auto-sync shared equipment template file from local disk / company server when modified
    try:
        status_out = get_settings_status()
        if status_out.auto_sync_on_startup and status_out.file_exists and status_out.needs_sync:
            db = SessionLocal()
            try:
                sync_from_template_file(db)
            finally:
                db.close()
    except Exception:  # noqa: BLE001
        pass
    yield


app = FastAPI(
    title="G5S-SOFTWARE API",
    version="1.1.0",
    description="Backend local para leitura de fluxos G5S Tools, banco de equipamentos, geração de memoriais e automação SDA Digital.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(settings.router)
app.include_router(equipments.router)
app.include_router(flows.router)
app.include_router(memorial.router)
app.include_router(sda_automation.router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "version": "1.1.0",
        "database": str(DB_PATH),
    }


# Serve built React frontend directly when available (standalone .exe / desktop mode)
if FRONTEND_DIST_DIR.exists() and (FRONTEND_DIST_DIR / "index.html").exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_frontend(full_path: str):
        candidate = FRONTEND_DIST_DIR / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST_DIR / "index.html"))
