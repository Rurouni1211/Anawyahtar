import threading
import time
import sys
import subprocess
import webview
import requests
import os

# =================CONFIGURATION=================
BACKEND_FILENAME = "anawyahtar"
HOST = "127.0.0.1"
PORT = "8000"
URL = f"http://{HOST}:{PORT}"
# ===============================================

backend_process = None


def start_backend():
    global backend_process

    python_exe = sys.executable

    # Hide console on Windows
    startupinfo = None
    creationflags = 0
    if os.name == "nt":
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startupinfo.wShowWindow = subprocess.SW_HIDE
        creationflags = subprocess.CREATE_NO_WINDOW

    print(f"System: Launching {BACKEND_FILENAME}...")

    backend_process = subprocess.Popen(
        [python_exe, "-m", "uvicorn", f"{BACKEND_FILENAME}:app", "--host", HOST, "--port", PORT],
        startupinfo=startupinfo,
        creationflags=creationflags,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )


def wait_for_server():
    print("System: Waiting for AI engine to load...")
    max_retries = 80
    for _ in range(max_retries):
        try:
            r = requests.get(URL, timeout=0.5)
            if r.status_code < 500:
                print("System: Engine Ready.")
                return True
        except Exception:
            time.sleep(0.2)
    return False


def on_closed():
    global backend_process
    print("System: Shutting down.")
    try:
        if backend_process and backend_process.poll() is None:
            backend_process.terminate()
            try:
                backend_process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                backend_process.kill()
    finally:
        os._exit(0)


if __name__ == "__main__":
    t = threading.Thread(target=start_backend, daemon=True)
    t.start()

    if wait_for_server():
        window = webview.create_window(
            "Jarvis AI",
            URL,
            width=1000,
            height=700,
            background_color="#0b0f14",
        )

        # ✅ Correct: run on_closed ONLY when the user closes the window
        window.events.closed += on_closed

        webview.start()
    else:
        # Show error + print backend stderr to help debug
        err = ""
        if backend_process:
            try:
                err = backend_process.stderr.read() or ""
            except Exception:
                pass

        print("Startup Error: Could not start backend.")
        if err.strip():
            print("---- uvicorn stderr ----")
            print(err)
            print("------------------------")

        if os.name == "nt":
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                0,
                f"Could not start {BACKEND_FILENAME}.py.\n\n{err[:1200]}",
                "Startup Error",
                16
            )

        if backend_process:
            backend_process.terminate()
