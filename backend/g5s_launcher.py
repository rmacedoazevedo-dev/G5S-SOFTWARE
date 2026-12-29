"""Standalone desktop launcher for G5S-SOFTWARE (works both via Python and PyInstaller .exe)."""

import socket
import threading
import time
import webbrowser

import uvicorn

from app.main import app


def _find_free_port(preferred: int = 8000) -> int:
    for port in range(preferred, preferred + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return 0


def _open_browser_when_ready(url: str) -> None:
    time.sleep(1.3)
    try:
        webbrowser.open(url)
    except Exception:  # noqa: BLE001
        pass


def main() -> None:
    port = _find_free_port(8000)
    url = f"http://127.0.0.1:{port}"
    print("=" * 64)
    print("  G5S-SOFTWARE — Automação de Fluxos & SDA Digital")
    print(f"  Abrindo no navegador: {url}")
    print("  Mantenha esta janela aberta enquanto utiliza o sistema.")
    print("  Pressione CTRL+C ou feche a janela para encerrar.")
    print("=" * 64)

    threading.Thread(target=_open_browser_when_ready, args=(url,), daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="info")


if __name__ == "__main__":
    main()
