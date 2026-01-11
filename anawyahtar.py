# import json
# import queue
# import sys
# import os
# import subprocess
# import requests
# import sounddevice as sd
# import numpy as np
# from vosk import Model, KaldiRecognizer

# # =========================
# # CONFIG
# # =========================
# MODEL_PATH_EN = "model_en"   # English Vosk folder
# MODEL_PATH_JA = "model_ja"   # Japanese Vosk folder
# SAMPLE_RATE = 16000

# # Ollama local model name (make sure you pulled it: ollama pull llama3.2:3b)
# OLLAMA_MODEL = "llama3.2:3b"

# # Prefer Japanese first; fallback to English
# PREFER_JA_FIRST = True

# # =========================
# # AUDIO INPUT
# # =========================
# audio_q: "queue.Queue[bytes]" = queue.Queue()

# def audio_callback(indata, frames, time, status):
#     if status:
#         print(status, file=sys.stderr)
#     audio_q.put(bytes(indata))

# def record_until_silence(max_seconds=8, silence_seconds=1.0, silence_threshold=0.008):
#     """
#     Record microphone input until a short silence is detected or max_seconds reached.
#     """
#     chunks = []
#     silent_for = 0.0
#     block_dur = 0.1  # seconds

#     with sd.RawInputStream(
#         samplerate=SAMPLE_RATE,
#         blocksize=int(SAMPLE_RATE * block_dur),
#         dtype="int16",
#         channels=1,
#         callback=audio_callback,
#     ):
#         elapsed = 0.0
#         while elapsed < max_seconds:
#             data = audio_q.get()
#             chunks.append(data)

#             samples = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
#             rms = float(np.sqrt(np.mean(samples * samples))) if len(samples) else 0.0

#             if rms < silence_threshold:
#                 silent_for += block_dur
#                 if silent_for >= silence_seconds and elapsed > 0.8:
#                     break
#             else:
#                 silent_for = 0.0

#             elapsed += block_dur

#     return b"".join(chunks)

# # =========================
# # STT (VOSK)
# # =========================
# def load_vosk_model(path: str) -> Model:
#     if not os.path.isdir(path):
#         raise FileNotFoundError(
#             f"Vosk model folder not found: '{path}'. "
#             f"Make sure you extracted the model and placed it here."
#         )
#     return Model(path)

# vosk_model_en = load_vosk_model(MODEL_PATH_EN)
# vosk_model_ja = load_vosk_model(MODEL_PATH_JA)

# def stt_with_model(audio_bytes: bytes, model: Model) -> str:
#     rec = KaldiRecognizer(model, SAMPLE_RATE)
#     rec.SetWords(False)
#     rec.AcceptWaveform(audio_bytes)
#     result = json.loads(rec.FinalResult())
#     return (result.get("text") or "").strip()

# def stt_multilang(audio_bytes: bytes) -> tuple[str, str]:
#     """
#     Returns (text, lang) where lang is 'ja' or 'en' or ''.
#     Strategy:
#       - Try preferred language first
#       - If empty, fallback to the other
#     """
#     if PREFER_JA_FIRST:
#         t_ja = stt_with_model(audio_bytes, vosk_model_ja)
#         if t_ja:
#             return t_ja, "ja"
#         t_en = stt_with_model(audio_bytes, vosk_model_en)
#         return t_en, ("en" if t_en else "")
#     else:
#         t_en = stt_with_model(audio_bytes, vosk_model_en)
#         if t_en:
#             return t_en, "en"
#         t_ja = stt_with_model(audio_bytes, vosk_model_ja)
#         return t_ja, ("ja" if t_ja else "")

# # =========================
# # LLM (OLLAMA)
# # =========================
# def ask_ollama(user_text: str, reply_lang: str = "auto") -> str:
#     """
#     reply_lang: 'auto' | 'en' | 'ja'
#     """
#     url = "http://localhost:11434/api/chat"

#     if reply_lang == "ja":
#         system_msg = (
#             "あなたはJarvisです。短く、丁寧に、行動指向で答えてください。"
#         )
#     elif reply_lang == "en":
#         system_msg = (
#             "You are Jarvis, a helpful assistant. Keep responses short, direct, and action-oriented."
#         )
#     else:
#         system_msg = (
#             "You are Jarvis. Reply in the same language as the user's message. "
#             "Keep responses short, direct, and action-oriented."
#         )

#     payload = {
#         "model": OLLAMA_MODEL,
#         "messages": [
#             {"role": "system", "content": system_msg},
#             {"role": "user", "content": user_text},
#         ],
#         "stream": False,
#     }

#     r = requests.post(url, json=payload, timeout=120)
#     r.raise_for_status()
#     data = r.json()
#     return (data.get("message", {}).get("content") or "").strip()

# # =========================
# # TTS (WINDOWS)
# # =========================
# def speak_windows(text: str):
#     ps = r"""
# Add-Type -AssemblyName System.Speech
# $speak = New-Object System.Speech.Synthesis.SpeechSynthesizer
# $speak.Rate = 0
# $speak.Speak([Console]::In.ReadToEnd())
# """
#     subprocess.run(
#         ["powershell", "-NoProfile", "-Command", ps],
#         input=text.encode("utf-8"),
#         check=False
#     )

# # Optional: try to select a Japanese voice if available (Windows depends on installed voices)
# def speak_windows_ja(text: str):
#     ps = r"""
# Add-Type -AssemblyName System.Speech
# $s = New-Object System.Speech.Synthesis.SpeechSynthesizer
# try { $s.SelectVoiceByHints([System.Speech.Synthesis.VoiceGender]::Female, [System.Speech.Synthesis.VoiceAge]::Adult, 0, (New-Object System.Globalization.CultureInfo("ja-JP"))) } catch {}
# $s.Rate = 0
# $s.Speak([Console]::In.ReadToEnd())
# """
#     subprocess.run(
#         ["powershell", "-NoProfile", "-Command", ps],
#         input=text.encode("utf-8"),
#         check=False
#     )

# def speak(text: str, lang: str = ""):
#     if lang == "ja":
#         speak_windows_ja(text)
#     else:
#         speak_windows(text)

# # =========================
# # AUTOMATION (WINDOWS)
# # =========================
# def run_automation(command: str) -> str:
#     """
#     Return a non-empty string if handled; otherwise return "".
#     """
#     c = command.lower().strip()

#     # Chrome
#     if "open chrome" in c or c == "chrome":
#         os.system("start chrome")
#         return "Opening Chrome."

#     # VS Code
#     if "open vscode" in c or "open visual studio code" in c or c == "vscode":
#         os.system("code")
#         return "Opening VS Code."

#     # Netflix (Windows Store app)
#     if "open netflix" in c or c == "netflix" or "netflix" in c or "ネトフリ" in command or "ネットフリックス" in command:
#         os.system(r"start shell:AppsFolder\4DF9E0F8.Netflix_mcm4njqhnhss8!Netflix.App")
#         return "Opening Netflix app."

#     # Example: run shell command
#     if c.startswith("run "):
#         shell_cmd = command[4:].strip()
#         try:
#             out = subprocess.check_output(shell_cmd, shell=True, stderr=subprocess.STDOUT, text=True)
#             return f"Done. Output:\n{out[:800]}"
#         except subprocess.CalledProcessError as e:
#             return f"Command failed:\n{e.output[:800]}"

#     return ""

# # =========================
# # MAIN LOOP
# # =========================
# def main():
#     print("Jarvis v0 (free, local) - EN + JA STT.")
#     print("Press Enter, speak, then pause. Type 'q' to quit.\n")
#     print(f"Using models: EN='{MODEL_PATH_EN}', JA='{MODEL_PATH_JA}'")
#     print(f"Ollama model: {OLLAMA_MODEL}\n")

#     while True:
#         user_in = input("Press Enter to talk (or type q): ").strip().lower()
#         if user_in == "q":
#             break

#         print("Listening...")
#         audio = record_until_silence()

#         text, lang = stt_multilang(audio)
#         if not text:
#             print("Heard nothing.")
#             continue

#         print(f"You ({lang or 'unknown'}): {text}")

#         # 1) Try automation first
#         auto = run_automation(text)
#         if auto:
#             print(f"Jarvis: {auto}")
#             speak(auto, lang="en")
#             continue

#         # 2) Otherwise ask local AI (reply in same language if possible)
#         reply_lang = "ja" if lang == "ja" else "en" if lang == "en" else "auto"
#         response = ask_ollama(text, reply_lang=reply_lang) or "Sorry, I couldn't generate a response."
#         print(f"Jarvis: {response}")
#         speak(response, lang=lang)

# if __name__ == "__main__":
#     main()

import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import asyncio
from typing import Optional, Set, Tuple

import numpy as np
import requests
import sounddevice as sd
import pyttsx3

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from vosk import Model, KaldiRecognizer

# =========================
# CONFIG
# =========================
MODEL_PATH_EN = "model_en"
MODEL_PATH_JA = "model_ja"
SAMPLE_RATE = 16000

# Your installed Ollama model:
OLLAMA_MODEL = "llama3.1:8b"

# Prefer Japanese first; fallback to English
PREFER_JA_FIRST = True

# Weather city
WEATHER_CITY = "Tokyo"

# =========================
# FASTAPI
# =========================
app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")

clients_lock = threading.Lock()
clients: Set[WebSocket] = set()

# Prevent multiple runs at once (including speaking)
flow_lock = threading.Lock()

# Serialize TTS so it never overlaps
tts_lock = threading.Lock()

# Each "Talk" gets an increasing id (helps debugging)
run_id_lock = threading.Lock()
run_id_counter = 0


def next_run_id() -> int:
    global run_id_counter
    with run_id_lock:
        run_id_counter += 1
        return run_id_counter


@app.get("/.well-known/appspecific/com.chrome.devtools.json")
def chrome_devtools_file():
    return Response(content="{}", media_type="application/json")


@app.get("/", response_class=HTMLResponse)
def root():
    with open("static/index.html", "r", encoding="utf-8") as f:
        return HTMLResponse(f.read())


# =========================
# WEATHER (FREE) - Open-Meteo
# =========================
def geocode_city(city: str) -> tuple[float, float, str]:
    url = "https://geocoding-api.open-meteo.com/v1/search"
    r = requests.get(
        url,
        params={"name": city, "count": 1, "language": "en", "format": "json"},
        timeout=15,
    )
    r.raise_for_status()
    data = r.json()
    results = data.get("results") or []
    if not results:
        raise RuntimeError(f"City not found: {city}")
    lat = float(results[0]["latitude"])
    lon = float(results[0]["longitude"])
    name = results[0].get("name", city)
    country = results[0].get("country", "")
    display = f"{name}{', ' + country if country else ''}"
    return lat, lon, display


def get_today_weather(city: str = WEATHER_CITY) -> str:
    lat, lon, display = geocode_city(city)
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "current_weather": True,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "timezone": "auto",
    }
    r = requests.get(url, params=params, timeout=15)
    r.raise_for_status()
    data = r.json()

    cw = data.get("current_weather") or {}
    daily = data.get("daily") or {}

    temp_now = cw.get("temperature")
    wind = cw.get("windspeed")
    tmax = (daily.get("temperature_2m_max") or [None])[0]
    tmin = (daily.get("temperature_2m_min") or [None])[0]
    pop = (daily.get("precipitation_probability_max") or [None])[0]

    parts = [f"Today's weather in {display}:"]
    if temp_now is not None:
        parts.append(f"now {temp_now}°C")
    if tmin is not None and tmax is not None:
        parts.append(f"min {tmin}°C / max {tmax}°C")
    if pop is not None:
        parts.append(f"rain chance {pop}%")
    if wind is not None:
        parts.append(f"wind {wind} km/h")

    return ". ".join(parts) + "."


# =========================
# AUDIO INPUT
# =========================
audio_q: "queue.Queue[bytes]" = queue.Queue()


def audio_callback(indata, frames, t, status):
    if status:
        print(status, file=sys.stderr)
    audio_q.put(bytes(indata))


def record_until_silence(
    max_seconds=8,
    silence_seconds=1.0,
    silence_threshold=0.008,
    stop_event: Optional[threading.Event] = None,
) -> bytes:
    chunks = []
    silent_for = 0.0
    block_dur = 0.1

    with sd.RawInputStream(
        samplerate=SAMPLE_RATE,
        blocksize=int(SAMPLE_RATE * block_dur),
        dtype="int16",
        channels=1,
        callback=audio_callback,
    ):
        elapsed = 0.0
        while elapsed < max_seconds:
            if stop_event and stop_event.is_set():
                break

            data = audio_q.get()
            chunks.append(data)

            samples = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
            rms = float(np.sqrt(np.mean(samples * samples))) if len(samples) else 0.0

            if rms < silence_threshold:
                silent_for += block_dur
                if silent_for >= silence_seconds and elapsed > 0.8:
                    break
            else:
                silent_for = 0.0

            elapsed += block_dur

    return b"".join(chunks)


# =========================
# STT (VOSK)
# =========================
def load_vosk_model(path: str) -> Model:
    if not os.path.isdir(path):
        raise FileNotFoundError(f"Vosk model folder not found: '{path}'")
    return Model(path)


vosk_model_en = load_vosk_model(MODEL_PATH_EN)
vosk_model_ja = load_vosk_model(MODEL_PATH_JA)


def stt_with_model(audio_bytes: bytes, model: Model) -> str:
    rec = KaldiRecognizer(model, SAMPLE_RATE)
    rec.SetWords(False)
    rec.AcceptWaveform(audio_bytes)
    result = json.loads(rec.FinalResult())
    return (result.get("text") or "").strip()


def stt_multilang(audio_bytes: bytes) -> Tuple[str, str]:
    if PREFER_JA_FIRST:
        t_ja = stt_with_model(audio_bytes, vosk_model_ja)
        if t_ja:
            return t_ja, "ja"
        t_en = stt_with_model(audio_bytes, vosk_model_en)
        return t_en, ("en" if t_en else "")
    else:
        t_en = stt_with_model(audio_bytes, vosk_model_en)
        if t_en:
            return t_en, "en"
        t_ja = stt_with_model(audio_bytes, vosk_model_ja)
        return t_ja, ("ja" if t_ja else "")


# =========================
# OLLAMA (LLM)
# =========================
def ask_ollama(user_text: str, reply_lang: str = "auto") -> str:
    base = "http://localhost:11434"

    if reply_lang == "ja":
        system_msg = (
            "あなたはJarvisです。短く丁寧に答えてください。"
            "ユーザーの入力が意味不明・途中・誤認識っぽい場合は、丁寧にもう一度言ってもらうように聞き返してください。"
        )
    elif reply_lang == "en":
        system_msg = (
            "You are Jarvis. Keep answers short and helpful. "
            "If the user's input looks like a transcription error or is too unclear, politely ask them to repeat."
        )
    else:
        system_msg = (
            "You are Jarvis. Reply in the same language as the user. "
            "Keep answers short. If unclear, ask them to repeat."
        )

    # sanity check (Ollama must respond)
    tags = requests.get(f"{base}/api/tags", timeout=5)
    tags.raise_for_status()

    chat_url = f"{base}/api/chat"
    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_text},
        ],
        "stream": False,
    }

    r = requests.post(chat_url, json=payload, timeout=120)
    r.raise_for_status()
    data = r.json()
    return (data.get("message", {}).get("content") or "").strip()


# =========================
# WINDOWS TTS (pyttsx3) - OFFLINE + RELIABLE
# =========================
_tts_engine = None
_tts_engine_lock = threading.Lock()


def _get_tts_engine():
    global _tts_engine
    with _tts_engine_lock:
        if _tts_engine is None:
            eng = pyttsx3.init()
            eng.setProperty("rate", 180)  # tweak if you want
            _tts_engine = eng
        return _tts_engine


def speak(text: str, lang: str):
    """
    Speaks EXACTLY the same text you show in UI (jarvis_text).
    No PowerShell quoting issues anymore.
    """
    if not text:
        return

    clean = " ".join(str(text).split())

    with tts_lock:
        eng = _get_tts_engine()

        # Best-effort Japanese voice pick (only if available on your Windows)
        if lang == "ja":
            try:
                voices = eng.getProperty("voices") or []
                for v in voices:
                    name = (getattr(v, "name", "") or "").lower()
                    vid = (getattr(v, "id", "") or "").lower()
                    if "japan" in name or "ja-jp" in vid or "japanese" in name:
                        eng.setProperty("voice", v.id)
                        break
            except Exception:
                pass

        eng.say(clean)
        eng.runAndWait()


# =========================
# AUTOMATION (STRICT)
# =========================
def normalize_text(s: str) -> str:
    s = (s or "").lower().strip()
    s = re.sub(r"\s+", " ", s)
    return s


def run_automation(command: str) -> str:
    c = normalize_text(command)

    netflix_cmds = {"netflix", "open netflix", "launch netflix", "start netflix"}
    chrome_cmds = {"chrome", "open chrome", "launch chrome", "start chrome"}
    vscode_cmds = {"vscode", "open vscode", "open visual studio code", "code"}

    if c in netflix_cmds or command.strip() in ("ネトフリ開いて", "ネットフリックス開いて", "ネットフリックスを開いて"):
        os.system(r"start shell:AppsFolder\4DF9E0F8.Netflix_mcm4njqhnhss8!Netflix.App")
        return "Opening Netflix app."

    if c in chrome_cmds:
        os.system("start chrome")
        return "Opening Chrome."

    if c in vscode_cmds:
        os.system("code")
        return "Opening VS Code."

    # Weather
    if c in ("weather", "today weather") or "天気" in command or "今日の天気" in command:
        try:
            return get_today_weather()
        except Exception:
            return "Sorry, I couldn't fetch the weather."

    # Shell run (must start with run )
    if c.startswith("run "):
        shell_cmd = command[4:].strip()
        if not shell_cmd:
            return "What should I run?"
        try:
            out = subprocess.check_output(shell_cmd, shell=True, stderr=subprocess.STDOUT, text=True)
            out = (out or "").strip()
            return f"Done. Output: {out[:200]}" if out else "Done."
        except Exception:
            return "Command failed."

    return ""  # IMPORTANT: fall back to LLM


# =========================
# UNCLEAR / TOO SHORT FILTER
# =========================
def is_unclear(text: str) -> bool:
    t = (text or "").strip()
    if not t:
        return True
    if len(t) <= 2:
        return True
    words = t.split()
    if len(words) <= 2 and t.lower() not in {"chrome", "netflix", "vscode", "weather"}:
        return True
    return False


def unclear_reply(lang: str) -> str:
    return "すみません、もう一度言ってください。" if lang == "ja" else "Sorry, I didn’t catch that. Can you say it again?"


# =========================
# WS BROADCAST
# =========================
async def ws_broadcast(payload: dict):
    msg = json.dumps(payload, ensure_ascii=False)
    dead = []
    with clients_lock:
        targets = list(clients)
    for ws in targets:
        try:
            await ws.send_text(msg)
        except Exception:
            dead.append(ws)
    if dead:
        with clients_lock:
            for ws in dead:
                clients.discard(ws)


# =========================
# TALKING ANIMATION
# =========================
def estimate_speech_seconds(text: str) -> float:
    n = len(text or "")
    return max(1.2, min(10.0, n / 12.0))


async def animate_talking(run_id: int, text: str):
    duration = estimate_speech_seconds(text)
    start = time.time()

    while True:
        elapsed = time.time() - start
        if elapsed >= duration:
            break

        phase = elapsed * 8.0
        mouth = 0.25 + 0.55 * (0.5 + 0.5 * float(np.sin(phase)))
        await ws_broadcast({"type": "mouth", "runId": run_id, "value": float(mouth)})
        await ws_broadcast({"type": "glow", "runId": run_id, "value": 1.0})
        await asyncio.sleep(0.05)

    for _ in range(5):
        await ws_broadcast({"type": "mouth", "runId": run_id, "value": 0.0})
        await ws_broadcast({"type": "glow", "runId": run_id, "value": 0.0})
        await asyncio.sleep(0.03)


# =========================
# MAIN JARVIS FLOW (ONE SHOT)
# =========================
def jarvis_one_shot(stop_event: threading.Event) -> Tuple[str, str, str]:
    audio = record_until_silence(stop_event=stop_event)
    text, lang = stt_multilang(audio)

    if not text:
        return "", "", ""

    # automation first
    auto = run_automation(text)
    if auto:
        return text, (lang or "en"), auto

    # if unclear, ask repeat (NO LLM)
    if is_unclear(text):
        return text, (lang or "en"), unclear_reply(lang or "en")

    # LLM
    reply_lang = "ja" if lang == "ja" else "en" if lang == "en" else "auto"
    try:
        response = ask_ollama(text, reply_lang=reply_lang)
        if not response:
            response = unclear_reply(lang or "en")
    except Exception:
        response = "Ollama is not available right now." if (lang or "en") != "ja" else "今はAIに接続できません。"

    return text, (lang or "en"), response


# =========================
# WEBSOCKET
# =========================
@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    with clients_lock:
        clients.add(ws)

    try:
        while True:
            data = await ws.receive_text()
            msg = json.loads(data)

            if msg.get("type") != "listen":
                continue

            # block if already running (including speaking)
            if not flow_lock.acquire(blocking=False):
                await ws.send_text(json.dumps({"type": "status", "text": "Busy..."}))
                continue

            run_id = next_run_id()
            await ws_broadcast({"type": "status", "text": "Listening...", "runId": run_id})

            stop_event = threading.Event()
            result = {"user_text": "", "lang": "", "jarvis_text": ""}

            def worker():
                try:
                    u, lg, j = jarvis_one_shot(stop_event)
                    result["user_text"] = u
                    result["lang"] = lg
                    result["jarvis_text"] = j
                finally:
                    stop_event.set()

            th = threading.Thread(target=worker, daemon=True)
            th.start()

            # wait for worker
            while not stop_event.is_set():
                await asyncio.sleep(0.1)

            if not result["user_text"]:
                await ws_broadcast({"type": "status", "text": "Heard nothing.", "runId": run_id})
                flow_lock.release()
                continue

            # send UI text (THIS is the exact text we will speak)
            await ws_broadcast({"type": "user", "lang": result["lang"], "text": result["user_text"], "runId": run_id})
            await ws_broadcast({"type": "jarvis", "lang": result["lang"], "text": result["jarvis_text"], "runId": run_id})
            await ws_broadcast({"type": "status", "text": "Speaking...", "runId": run_id})

            # Speak + animate concurrently
            speak_task = asyncio.to_thread(speak, result["jarvis_text"], result["lang"])
            anim_task = animate_talking(run_id, result["jarvis_text"])

            await asyncio.gather(speak_task, anim_task)

            await ws_broadcast({"type": "status", "text": "Ready.", "runId": run_id})
            flow_lock.release()

    except WebSocketDisconnect:
        pass
    finally:
        with clients_lock:
            clients.discard(ws)
        if flow_lock.locked():
            try:
                flow_lock.release()
            except Exception:
                pass
