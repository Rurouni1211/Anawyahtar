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
import subprocess
import sys
import threading
import time
import re
import datetime
import warnings
from typing import Optional, Set, Tuple

import numpy as np
import requests
import sounddevice as sd
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from vosk import Model, KaldiRecognizer
from googlesearch import search

# =========================
# WEB SEARCH IMPORT FIX
# =========================
try:
    from duckduckgo_search import DDGS
except ImportError:
    try:
        from ddgs import DDGS
    except ImportError:
        pass
warnings.filterwarnings("ignore", category=RuntimeWarning, module="duckduckgo_search")

# =========================
# CONFIG
# =========================
MODEL_PATH_EN = "model_en"
MODEL_PATH_JA = "model_ja"
SAMPLE_RATE = 16000
OLLAMA_MODEL = "llama3.1:8b" 

app = FastAPI()
if not os.path.exists("static"):
    os.makedirs("static")
app.mount("/static", StaticFiles(directory="static"), name="static")

clients_lock = threading.Lock()
clients: Set[WebSocket] = set()

# =========================
# WEB SEARCH & WEATHER
# =========================
WEATHER_CITY = "KOBE"


def search_web(query: str) -> str:
    print(f"DEBUG: Google Searching for: {query}")
    try:
        context = "Here is the latest news from Google:\n"
        results = search(f"{query} latest news", num_results=3, advanced=True)
        
        count = 0
        for res in results:
            count += 1
            context += f"{count}. {res.title}: {res.description}\n"
            
        if count == 0: return ""
        return context
    except Exception as e:
        print(f"Search Error: {e}")
        return ""

def geocode_city(city: str) -> tuple[float, float, str]:
    url = "https://geocoding-api.open-meteo.com/v1/search"
    r = requests.get(url, params={"name": city, "count": 1, "language": "en", "format": "json"}, timeout=15)
    r.raise_for_status()
    data = r.json()
    results = data.get("results") or []
    if not results: raise RuntimeError(f"City not found: {city}")
    return float(results[0]["latitude"]), float(results[0]["longitude"]), f"{results[0].get('name')}, {results[0].get('country','')}"

def get_today_weather(city: str = WEATHER_CITY) -> str:
    lat, lon, display = geocode_city(city)
    url = "https://api.open-meteo.com/v1/forecast"
    params = {"latitude": lat, "longitude": lon, "current_weather": True, "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max", "timezone": "auto"}
    r = requests.get(url, params=params, timeout=15)
    r.raise_for_status()
    data = r.json()
    cw = data.get("current_weather") or {}
    daily = data.get("daily") or {}
    parts = [f"Today's weather in {display}:"]
    if cw.get("temperature") is not None: parts.append(f"now {cw['temperature']}°C")
    if daily.get("temperature_2m_max"): parts.append(f"max {daily['temperature_2m_max'][0]}°C")
    if daily.get("precipitation_probability_max"): parts.append(f"rain chance {daily['precipitation_probability_max'][0]}%")
    return ". ".join(parts) + "."

# =========================
# AUDIO INPUT
# =========================
audio_q: "queue.Queue[bytes]" = queue.Queue()

def audio_callback(indata, frames, t, status):
    if status: print(status, file=sys.stderr)
    audio_q.put(bytes(indata))

def record_until_silence(max_seconds=8, silence_seconds=1.0, silence_threshold=0.008, stop_event: Optional[threading.Event] = None) -> bytes:
    chunks = []
    silent_for = 0.0
    block_dur = 0.1
    # Note: Use device=1 (or your mic ID) if needed. None = Default.
    with sd.RawInputStream(samplerate=SAMPLE_RATE, blocksize=int(SAMPLE_RATE * block_dur), dtype="int16", channels=1, callback=audio_callback, device=None):
        elapsed = 0.0
        while elapsed < max_seconds:
            if stop_event and stop_event.is_set(): break
            
            # Get raw audio bytes
            data = audio_q.get()
            chunks.append(data)

            # Convert to float for analysis
            samples = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0

            # --- FIX: BOOST VOLUME (SENSITIVITY) ---
            # Multiply by 2.5 to make the silence detector more sensitive
            samples = samples * 2.5 
            # ---------------------------------------

            # Calculate loudness (RMS)
            rms = float(np.sqrt(np.mean(samples * samples))) if len(samples) else 0.0

            if rms < silence_threshold:
                silent_for += block_dur
                if silent_for >= silence_seconds and elapsed > 0.8: break
            else:
                silent_for = 0.0
            
            elapsed += block_dur

    return b"".join(chunks)

# =========================
# STT (DUAL LANGUAGE)
# =========================
def load_vosk_model(path: str) -> Model:
    if not os.path.isdir(path): raise FileNotFoundError(f"Vosk model folder not found: '{path}'")
    return Model(path)

vosk_model_en = load_vosk_model(MODEL_PATH_EN)
vosk_model_ja = load_vosk_model(MODEL_PATH_JA)

def stt_with_model(audio_bytes: bytes, model: Model) -> str:
    rec = KaldiRecognizer(model, SAMPLE_RATE)
    rec.SetWords(False)
    rec.AcceptWaveform(audio_bytes)
    return (json.loads(rec.FinalResult()).get("text") or "").strip()

def stt_multilang(audio_bytes: bytes) -> Tuple[str, str]:
    text_en = stt_with_model(audio_bytes, vosk_model_en)
    text_ja = stt_with_model(audio_bytes, vosk_model_ja)
    
    if text_en and not text_ja: return text_en, "en"
    if text_ja and not text_en: return text_ja, "ja"
    if len(text_en) > len(text_ja): return text_en, "en"
    elif len(text_ja) > 0: return text_ja, "ja"
    return "", ""

# =========================
# SMART FIXER (NEW)
# =========================
def fix_speech_errors(text: str) -> str:
    """Auto-corrects common mistakes from the small model."""
    t = text.lower()
    corrections = {
        "open rome": "open chrome",
        "open crow": "open chrome",
        "open room": "open chrome",
        "chrome road": "chrome",
        "net flix": "netflix",
        "netflicks": "netflix",
        "net flicks": "netflix",
        "affleck": "netflix",
        "visual studio": "vscode",
        "open code": "open vscode",
        "open the code": "open vscode",
        "weather like": "weather",
        "whether": "weather"
    }
    for wrong, right in corrections.items():
        if wrong in t:
            t = t.replace(wrong, right)
            print(f"DEBUG FIX: Replaced '{wrong}' with '{right}'")
    return t

# =========================
# LLM (OLLAMA + CONTEXT)
# =========================
def ask_ollama(user_text: str, reply_lang: str = "auto", context: str = "") -> str:
    base = "http://localhost:11434"
    today_str = datetime.datetime.now().strftime("%Y-%m-%d")
    
    if reply_lang == "ja": 
        system_msg = f"現在の日付は{today_str}です。あなたはJarvisです。検索結果に基づいて、最新の情報を短く答えてください。"
    else: 
        system_msg = f"Today's date is {today_str}. You are Jarvis. Answer strictly based on the search context provided. Do not use outdated training data."

    if context:
        system_msg += f"\n\nSEARCH CONTEXT:\n{context}\n\nINSTRUCTION: Ignore your internal knowledge if it conflicts with the context."

    try:
        chat_url = f"{base}/api/chat"
        payload = {"model": OLLAMA_MODEL, "messages": [{"role": "system", "content": system_msg}, {"role": "user", "content": user_text}], "stream": False}
        r = requests.post(chat_url, json=payload, timeout=60)
        if r.status_code == 200: return (r.json().get("message", {}).get("content") or "").strip()
        
        gen_url = f"{base}/api/generate"
        payload = {"model": OLLAMA_MODEL, "prompt": f"{system_msg}\n\nUser: {user_text}\nJarvis:", "stream": False}
        r = requests.post(gen_url, json=payload, timeout=60)
        r.raise_for_status()
        return (r.json().get("response") or "").strip()
    except Exception as e:
        print(f"Ollama Error: {e}")
        return "I am having trouble accessing my brain right now."

# =========================
# TTS (SAFE)
# =========================
def speak_windows(text: str):
    ps = r"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$enVoice = $s.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -like 'en-*' } | Select-Object -First 1
if ($enVoice) { $s.SelectVoice($enVoice.VoiceInfo.Name) }
$s.Rate = 0
$s.Speak([Console]::In.ReadToEnd())
"""
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], input=text.encode("utf-8"), check=False)

def speak_windows_ja(text: str):
    ps = r"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
try { $s.SelectVoiceByHints([System.Speech.Synthesis.VoiceGender]::Female, [System.Speech.Synthesis.VoiceAge]::Adult, 0, (New-Object System.Globalization.CultureInfo("ja-JP"))) } catch {}
$s.Rate = 0
$s.Speak([Console]::In.ReadToEnd())
"""
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], input=text.encode("utf-8"), check=False)

def speak(text: str, lang: str):
    if lang == "ja": speak_windows_ja(text)
    else: speak_windows(text)

# =========================
# AUTOMATION & LOGIC
# =========================
def run_automation(command: str) -> tuple[str, str]:
    c = command.lower().strip()
    print(f"DEBUG AUTOMATION: Checking -> '{c}'")

    if "open chrome" in c or c == "chrome":
        os.system("start chrome")
        return "Opening Chrome.", ""

    if "open vscode" in c or c == "vscode":
        os.system("code")
        return "Opening VS Code.", ""

    # NETFLIX FIX (Indentation Corrected)
    if "open netflix" in c or c == "netflix" or "net flix" in c or "netflicks" in c or "net flicks" in c or "flicks" in c:
        os.system(r"start shell:AppsFolder\4DF9E0F8.Netflix_mcm4njqhnhss8!Netflix.App")
        return "Opening Netflix app.", ""

    if "weather" in c or "today weather" in c or "天気" in command:
        try: return get_today_weather(), ""
        except: return "I couldn't get the weather.", ""

    # SEARCH TRIGGERS
    triggers = ["search", "news", "google", "find", "latest", "what is", "who is", "match", "score"]
    
    if any(t in c for t in triggers) or "manchester" in c or "united" in c or "liverpool" in c:
        clean_query = c
        for t in triggers: clean_query = clean_query.replace(t, "").strip()
        if len(clean_query) < 2: clean_query = c
        return "", search_web(clean_query)

    return "", ""

# =========================
# ANIMATION
# =========================
async def ws_broadcast(payload: dict):
    msg = json.dumps(payload, ensure_ascii=False)
    with clients_lock: targets = list(clients)
    for ws in targets:
        try: await ws.send_text(msg)
        except: 
            with clients_lock: clients.discard(ws)

async def animate_talking(text: str):
    duration = max(1.2, min(12.0, len(text) / 10.0))
    start = time.time()
    while (time.time() - start) < duration:
        phase = (time.time() - start) * 8.0
        mouth = 0.25 + 0.55 * (0.5 + 0.5 * np.sin(phase))
        await ws_broadcast({"type": "mouth", "value": float(mouth)})
        await ws_broadcast({"type": "glow", "value": 1.0})
        time.sleep(0.05)
    for _ in range(5):
        await ws_broadcast({"type": "mouth", "value": 0.0})
        await ws_broadcast({"type": "glow", "value": 0.0})
        time.sleep(0.03)

# =========================
# MAIN FLOW
# =========================
flow_lock = threading.Lock()

def jarvis_one_shot(stop_event: threading.Event, text_input: str = None) -> Tuple[str, str, str]:
    if text_input:
        text = text_input
        lang = "ja" if re.search(r'[\u3040-\u309F\u30A0-\u30FF\u4E00-\u9FAF]', text) else "en"
    else:
        audio = record_until_silence(stop_event=stop_event)
        text, lang = stt_multilang(audio)
    
    if not text: return "", "", ""

    # 1. APPLY FIXES
    text = fix_speech_errors(text)
    
    # 2. AUTOMATION
    auto_reply, search_context = run_automation(text)
    if auto_reply: return text, lang or "en", auto_reply

    # 3. LLM
    reply_lang = "ja" if lang == "ja" else "en" if lang == "en" else "auto"
    response = ask_ollama(text, reply_lang=reply_lang, context=search_context) or "Sorry, I couldn't generate a response."
    
    return text, lang or "en", response

@app.get("/", response_class=HTMLResponse)
def root():
    with open("static/index.html", "r", encoding="utf-8") as f: return HTMLResponse(f.read())

@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    with clients_lock: clients.add(ws)
    try:
        while True:
            data = await ws.receive_text()
            msg = json.loads(data)
            
            # --- TEXT INPUT ---
            if msg.get("type") == "text":
                if not flow_lock.acquire(blocking=False):
                    await ws.send_text(json.dumps({"type": "status", "text": "Busy..."}))
                    continue
                
                user_input = msg.get("text")
                await ws_broadcast({"type": "status", "text": "Thinking..."})
                
                res_holder = {}
                th = threading.Thread(target=lambda: res_holder.update(zip(["u","l","j"], jarvis_one_shot(threading.Event(), text_input=user_input))))
                th.start()
                while th.is_alive():
                    await ws_broadcast({"type": "status", "text": "Thinking..."})
                    time.sleep(0.1)
                
                u, l, j = res_holder.get("u"), res_holder.get("l"), res_holder.get("j")
                
                if u:
                    await ws_broadcast({"type": "user", "lang": l, "text": u})
                    await ws_broadcast({"type": "jarvis", "lang": l, "text": j})
                    
                    tts_done = threading.Event()
                    def tts_wrapper():
                        is_ja = bool(re.search(r'[\u3040-\u309F\u30A0-\u30FF\u4E00-\u9FAF]', j))
                        speak(j, "ja" if is_ja else "en")
                        tts_done.set()
                    threading.Thread(target=tts_wrapper, daemon=True).start()
                    
                    await animate_talking(j)
                    while not tts_done.is_set(): time.sleep(0.05)
                
                flow_lock.release()
                await ws_broadcast({"type": "status", "text": "Ready."})

            # --- AUDIO INPUT ---
            elif msg.get("type") == "listen":
                if not flow_lock.acquire(blocking=False):
                    await ws.send_text(json.dumps({"type": "status", "text": "Busy..."}))
                    continue
                
                stop_event = threading.Event()
                await ws_broadcast({"type": "status", "text": "Listening..."})
                res = {"u": "", "l": "", "j": ""}
                
                def worker():
                    try:
                        u, l, j = jarvis_one_shot(stop_event)
                        res["u"], res["l"], res["j"] = u, l, j
                    finally: stop_event.set()
                
                threading.Thread(target=worker, daemon=True).start()
                while not stop_event.is_set():
                    await ws_broadcast({"type": "status", "text": "Processing..."})
                    time.sleep(0.2)
                flow_lock.release()

                if not res["u"]:
                    await ws_broadcast({"type": "status", "text": "Heard nothing."})
                    continue

                await ws_broadcast({"type": "user", "lang": res["l"], "text": res["u"]})
                await ws_broadcast({"type": "jarvis", "lang": res["l"], "text": res["j"]})
                await ws_broadcast({"type": "status", "text": "Speaking..."})

                tts_done = threading.Event()
                def tts_worker():
                    try:
                        is_ja = bool(re.search(r'[\u3040-\u309F\u30A0-\u30FF\u4E00-\u9FAF]', res["j"]))
                        speak(res["j"], "ja" if is_ja else "en")
                    finally: tts_done.set()
                
                threading.Thread(target=tts_worker, daemon=True).start()
                await animate_talking(res["j"])
                while not tts_done.is_set(): time.sleep(0.05)
                await ws_broadcast({"type": "status", "text": "Ready."})

    except WebSocketDisconnect: pass
    finally:
        with clients_lock: clients.discard(ws)