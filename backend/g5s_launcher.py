"""Standalone native desktop launcher for G5S-SOFTWARE (PyWebView + embedded FastAPI)."""

import socket
import threading
import time
import urllib.request
import webbrowser

import uvicorn

from app.main import app
from app.services.settings_service import set_active_webview_window


def _find_free_port(preferred: int = 8000) -> int:
    for port in range(preferred, preferred + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return 0


def _wait_for_server(url: str, timeout_s: float = 12.0) -> bool:
    deadline = time.time() + timeout_s
    health_url = f"{url}/api/health"
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(health_url, timeout=1.0) as resp:
                if resp.status == 200:
                    return True
        except Exception:  # noqa: BLE001
            time.sleep(0.15)
    return False


def _run_uvicorn(port: int) -> None:
    # Avoid configure_logging crash under PyInstaller --windowed where sys.stdout may be None
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
        log_config=None,
    )


def main() -> None:
    port = _find_free_port(8000)
    url = f"http://127.0.0.1:{port}"

    server_thread = threading.Thread(target=_run_uvicorn, args=(port,), daemon=True)
    server_thread.start()
    _wait_for_server(url)

    # Prefer native desktop window via PyWebView (Microsoft Edge WebView2 on Windows)
    try:
        import webview

        window = webview.create_window(
            title="G5S-SOFTWARE — Automação de Fluxos & SDA Digital",
            url=url,
            width=1360,
            height=840,
            min_size=(1024, 680),
            text_select=True,
        )
        set_active_webview_window(window)
        webview.start(debug=False)
        return
    except Exception:  # noqa: BLE001
        pass

    # Fallback: open in default system browser if WebView2 / PyWebView is unavailable
    try:
        webbrowser.open(url)
    except Exception:  # noqa: BLE001
        pass

    try:
        while server_thread.is_alive():
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
