import threading
import time
import sys
import subprocess
import webview
import requests

URL = "http://127.0.0.1:8000"

def start_backend():
    # Start FastAPI
    subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "anawyahtar:app", "--port", "8000"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

def wait_server():
    for _ in range(80):
        try:
            r = requests.get(URL, timeout=1.0)
            if r.status_code == 200:
                return True
        except Exception:
            pass
        time.sleep(0.25)
    return False

if __name__ == "__main__":
    threading.Thread(target=start_backend, daemon=True).start()

    if not wait_server():
        print("Backend not ready. Try running: uvicorn anawyahtar:app --port 8000")
        raise SystemExit(1)

    webview.create_window(
        "Jarvis Desktop",
        URL,
        width=1200,
        height=800,
        background_color="#0b0f14",
    )
    webview.start()
