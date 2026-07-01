"""
Desktop launcher for DataInsight Studio.

Boots the Streamlit server in-process and opens the UI in its OWN clean window
(no browser tabs or address bar) using the browser's "app mode". Microsoft Edge
is built into Windows 10/11, so this needs no extra dependency and adds no build
risk. Closing the window shuts the whole app (and server) down. If no suitable
browser is found, it falls back to a normal browser tab.
"""
import os
import sys
import time
import socket
import shutil
import tempfile
import threading
import subprocess
import webbrowser

# Make bundled modules importable both in dev and inside the PyInstaller bundle
BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(BASE, "app")
sys.path.insert(0, APP_DIR)

PORT = 8501
URL = f"http://localhost:{PORT}"


def _wait_for_server(timeout=60):
    """Wait until the Streamlit server is accepting connections."""
    end = time.time() + timeout
    while time.time() < end:
        try:
            with socket.create_connection(("127.0.0.1", PORT), timeout=1):
                return True
        except OSError:
            time.sleep(0.4)
    return False


def _find_browser():
    """Locate Edge (preferred, always on Win10/11) or Chrome."""
    candidates = [
        os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
    ]
    for c in candidates:
        if c and os.path.exists(c):
            return c
    return shutil.which("msedge") or shutil.which("chrome")


def _open_window():
    _wait_for_server()
    # Close the PyInstaller splash once the server is up (frozen builds only)
    try:
        import pyi_splash  # type: ignore
        pyi_splash.close()
    except Exception:
        pass

    browser = _find_browser()
    if browser:
        # A dedicated user-data-dir gives an isolated window whose process stays
        # alive for the window's lifetime, so we can detect when it's closed.
        udd = os.path.join(tempfile.gettempdir(), "DataInsightStudioApp")
        try:
            proc = subprocess.Popen([
                browser, f"--app={URL}", f"--user-data-dir={udd}",
                "--no-first-run", "--no-default-browser-check",
                "--window-size=1440,900",
            ])
            proc.wait()      # blocks until the user closes the app window
            os._exit(0)      # then shut the whole app (and server) down
            return
        except Exception:
            pass
    # Fallback: open a normal browser tab
    webbrowser.open(URL)


def main():
    threading.Thread(target=_open_window, daemon=True).start()

    from streamlit.web import cli as stcli
    sys.argv = [
        "streamlit", "run", os.path.join(APP_DIR, "main.py"),
        "--server.port", str(PORT),
        "--server.headless", "true",
        "--global.developmentMode", "false",
        "--browser.gatherUsageStats", "false",
        # Force the LIGHT theme directly, so it's correct even when the packaged
        # app can't locate the bundled .streamlit/config.toml (this is what fixes
        # the dark tabs/widgets in the build).
        "--theme.base", "light",
        "--theme.primaryColor", "#22C55E",
        "--theme.backgroundColor", "#FFFFFF",
        "--theme.secondaryBackgroundColor", "#F4F5FB",
        "--theme.textColor", "#1A1A2E",
    ]
    sys.exit(stcli.main())


if __name__ == "__main__":
    main()
