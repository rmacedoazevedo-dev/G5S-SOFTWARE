from pathlib import Path
import os
import shutil
import sys

IS_FROZEN = getattr(sys, "frozen", False)

if IS_FROZEN:
    # PyInstaller bundle: read-only assets live in _MEIPASS, writable data lives next to the .exe
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    EXE_DIR = Path(sys.executable).resolve().parent
    APP_DIR = BUNDLE_DIR / "app"
    REPO_ROOT = EXE_DIR
    FRONTEND_DIST_DIR = BUNDLE_DIR / "frontend_dist"
else:
    APP_DIR = Path(__file__).resolve().parent
    REPO_ROOT = Path(__file__).resolve().parents[2]
    FRONTEND_DIST_DIR = REPO_ROOT / "frontend" / "dist"

DATA_DIR = Path(os.getenv("G5S_DATA_DIR", str(REPO_ROOT / "data")))
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = Path(os.getenv("G5S_DB_PATH", str(DATA_DIR / "g5s_local.db")))
DATABASE_URL = f"sqlite:///{DB_PATH}"
SETTINGS_PATH = Path(os.getenv("G5S_SETTINGS_PATH", str(DATA_DIR / "g5s_settings.json")))

BUNDLED_SELECTORS_PATH = APP_DIR / "data" / "sda_selectors.json"
G5S_LOGO_WHITE_PATH = APP_DIR / "data" / "templates" / "g5s-logo-white.png"

if os.getenv("G5S_SDA_SELECTORS_PATH"):
    SDA_SELECTORS_PATH = Path(os.environ["G5S_SDA_SELECTORS_PATH"])
elif IS_FROZEN:
    # Copy default selectors next to executable so user can edit and persist them
    SDA_SELECTORS_PATH = DATA_DIR / "sda_selectors.json"
    if not SDA_SELECTORS_PATH.exists() and BUNDLED_SELECTORS_PATH.exists():
        shutil.copy2(BUNDLED_SELECTORS_PATH, SDA_SELECTORS_PATH)
else:
    SDA_SELECTORS_PATH = BUNDLED_SELECTORS_PATH

PLAYWRIGHT_PROFILE_DIR = Path(
    os.getenv("G5S_PLAYWRIGHT_PROFILE_DIR", str(DATA_DIR / "playwright_profile"))
)

CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]
