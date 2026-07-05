"""
JARVIS - Local Voice/Text PC Assistant
========================================
A JARVIS-style assistant that runs entirely on your own machine.
- Chat "brain" powered by a local AI model via Ollama (free, no API key,
  no internet needed after the model is downloaded).
- Voice input (speech-to-text) and voice output (text-to-speech).
- Can open apps, search the web, check weather, read system stats,
  browse files, control volume, lock/shutdown/restart your PC.

SETUP
-----
See README.md for full setup instructions. Short version:
1. Install Ollama from https://ollama.com and run: ollama pull llama3.2
2. pip install -r requirements.txt
3. python jarvis.py

USAGE
-----
- Type a command and press Enter, OR
- Type just "v" and press Enter to speak your command instead.
- Type "mute" / "unmute" to toggle spoken responses.
- Type "help" to see example commands.
- Type "exit" to quit.
"""

import os
import re
import sys
import time
import ctypes
import threading
import subprocess
import webbrowser
from datetime import datetime

import requests

try:
    import pyttsx3
except ImportError:
    pyttsx3 = None

try:
    import speech_recognition as sr
except ImportError:
    sr = None

try:
    import psutil
except ImportError:
    psutil = None

try:
    import sounddevice as sd
except ImportError:
    sd = None

import numpy as np

from apps_config import APPS
from clap_listener import ClapDetector
from audio_stream import MicStream

try:
    from hud import JarvisHUD
except ImportError:
    JarvisHUD = None

# ----------------------------------------------------------------------
# Configuration
# ----------------------------------------------------------------------

HUD_ENABLED = True  # set False to run console-only, no visual interface

OLLAMA_URL = "http://localhost:11434/api/chat"
OLLAMA_MODEL = "llama3.2"  # change this if you pulled a different model

ASSISTANT_NAME = "Jarvis"
USER_NAME = "Veer"
GREETING = f"Hello {USER_NAME}, how may I assist you today?"

SYSTEM_PROMPT = (
    "You are JARVIS, a helpful, concise AI assistant running locally on "
    "the user's own PC. Keep answers brief and conversational, like a "
    "spoken assistant would. Avoid long lists or markdown formatting "
    "since responses may be read aloud."
)

MAX_HISTORY_TURNS = 10  # how many past exchanges to keep for context

# Clap-to-wake settings. Run `python clap_listener.py` to calibrate this
# for your microphone/room, then adjust the number below.
CLAP_ENABLED = True
CLAP_THRESHOLD = 10

_busy = threading.Event()  # set while a clap-triggered command is being handled
mic_stream = None  # created in main(), a single continuously-open mic stream

hud = None  # set in main(); global so speak()/listen()/etc can update it

# ----------------------------------------------------------------------
# Text-to-speech
# ----------------------------------------------------------------------

_muted = False

MIC_SUPPRESS_AFTER_SPEAKING = 0  # seconds to ignore the mic after JARVIS talks


def speak(text):
    print(f"{ASSISTANT_NAME}: {text}")
    if hud is not None:
        hud.set_state("speaking")
        hud.set_text(text)
    if not (_muted or pyttsx3 is None):
        try:
            engine = pyttsx3.init()
            engine.setProperty("rate", 175)
            engine.say(text)
            engine.runAndWait()
            engine.stop()
        except Exception as e:
            print(f"(TTS error, continuing without voice: {e})")
    if mic_stream is not None:
        mic_stream.suppress(MIC_SUPPRESS_AFTER_SPEAKING)
    if hud is not None:
        hud.set_state("idle")


# ----------------------------------------------------------------------
# Speech-to-text
# ----------------------------------------------------------------------

LISTEN_DURATION = 4    # seconds of audio captured per voice command
PRE_LISTEN_DELAY = 0.2    # seconds to wait after the prompt before recording starts
SAMPLE_RATE = 48000  # your mic's native rate over WASAPI (see README if you switch PCs)
MIC_DEVICE = 9       # sounddevice device index for your mic — run
                      # `python -c "import sounddevice as sd; print(sd.query_devices())"`
                      # to find yours if this doesn't work


def listen(duration=LISTEN_DURATION, pre_delay=None):
    """Capture one spoken utterance from the microphone and transcribe it."""
    if pre_delay is None:
        pre_delay = PRE_LISTEN_DELAY
    if sr is None:
        speak("Voice recognition isn't installed. Run pip install -r requirements.txt.")
        return None
    if mic_stream is None:
        speak("The microphone stream isn't running.")
        return None

    recognizer = sr.Recognizer()
    if hud is not None:
        hud.set_state("processing")
        hud.set_text("Get ready...")

    time.sleep(pre_delay)

    if hud is not None:
        hud.set_state("listening")
        hud.set_text("")

    print(f"Listening... (speak now, you have {duration}s)")
    mic_stream.clear()
    time.sleep(duration)
    audio_np = mic_stream.get_last_seconds(duration)

    if hud is not None:
        hud.set_state("processing")

    audio_data = sr.AudioData(audio_np.tobytes(), SAMPLE_RATE, 2)

    try:
        text = recognizer.recognize_google(audio_data)
        print(f"You said: {text}")
        if hud is not None:
            hud.set_text(f'You said: "{text}"')
        return text
    except sr.UnknownValueError:
        speak("Sorry, I didn't catch that.")
        return None
    except sr.RequestError:
        speak("Speech recognition needs an internet connection and it's unavailable right now.")
        return None


# ----------------------------------------------------------------------
# Local AI chat (Ollama)
# ----------------------------------------------------------------------

def ask_local_ai(user_text, history):
    if hud is not None:
        hud.set_state("processing")
        hud.set_text("Thinking...")

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(history)
    messages.append({"role": "user", "content": user_text})

    try:
        resp = requests.post(
            OLLAMA_URL,
            json={"model": OLLAMA_MODEL, "messages": messages, "stream": False},
            timeout=60,
        )
        resp.raise_for_status()
        data = resp.json()
        reply = data.get("message", {}).get("content", "").strip()
        if not reply:
            return "I didn't get a response from the local model."
        return reply
    except requests.exceptions.ConnectionError:
        return (
            "I can't reach the local AI model. Make sure Ollama is running "
            "(run 'ollama serve' or open the Ollama app), and that you've "
            f"pulled the '{OLLAMA_MODEL}' model with 'ollama pull {OLLAMA_MODEL}'."
        )
    except requests.exceptions.RequestException as e:
        return f"Something went wrong talking to the local AI model: {e}"


# ----------------------------------------------------------------------
# PC control actions
# ----------------------------------------------------------------------

def open_app(name):
    key = name.strip().lower()
    if key in APPS:
        try:
            subprocess.Popen(APPS[key], shell=True)
            return f"Opening {name}."
        except Exception as e:
            return f"I couldn't open {name}: {e}"
    else:
        # Fall back to trying it as a raw command, in case it's on PATH
        try:
            subprocess.Popen(key, shell=True)
            return f"Trying to open {name}."
        except Exception:
            known = ", ".join(sorted(APPS.keys()))
            return f"I don't know an app called '{name}'. Known apps: {known}."


def web_search(query):
    url = "https://www.google.com/search?q=" + requests.utils.quote(query)
    webbrowser.open(url)
    return f"Searching the web for {query}."


def get_weather(city):
    city = city.strip() or "auto"
    try:
        r = requests.get(f"https://wttr.in/{requests.utils.quote(city)}?format=3", timeout=8)
        r.raise_for_status()
        return r.text.strip()
    except requests.exceptions.RequestException:
        return "I couldn't fetch the weather right now — check your internet connection."


def system_status():
    if psutil is None:
        return "System monitoring isn't installed. Run pip install -r requirements.txt."
    cpu = psutil.cpu_percent(interval=0.5)
    mem = psutil.virtual_memory().percent
    parts = [f"CPU usage is {cpu} percent", f"memory usage is {mem} percent"]
    battery = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
    if battery is not None:
        state = "charging" if battery.power_plugged else "on battery"
        parts.append(f"battery is at {int(battery.percent)} percent, {state}")
    return ", ".join(parts) + "."


def list_files(folder):
    folder = os.path.expanduser(folder.strip() or ".")
    if not os.path.isdir(folder):
        return f"I can't find a folder at {folder}."
    try:
        entries = os.listdir(folder)
    except PermissionError:
        return f"I don't have permission to read {folder}."
    if not entries:
        return f"{folder} is empty."
    preview = entries[:15]
    more = f" and {len(entries) - 15} more" if len(entries) > 15 else ""
    return f"{folder} contains: " + ", ".join(preview) + more


def open_file_or_folder(path):
    path = os.path.expanduser(path.strip())
    if not os.path.exists(path):
        return f"I can't find {path}."
    try:
        os.startfile(path)  # Windows-only
        return f"Opening {path}."
    except Exception as e:
        return f"I couldn't open {path}: {e}"


def volume_control(direction):
    # Virtual key codes for volume media keys
    VK = {"up": 0xAF, "down": 0xAE, "mute": 0xAD}
    code = VK.get(direction)
    if code is None:
        return "I didn't understand that volume command."
    ctypes.windll.user32.keybd_event(code, 0, 0, 0)
    ctypes.windll.user32.keybd_event(code, 0, 2, 0)  # key up
    return f"Volume {direction}."


def lock_pc():
    ctypes.windll.user32.LockWorkStation()
    return "Locking your PC."


def shutdown_or_restart(action):
    flag = "/s" if action == "shutdown" else "/r"
    verb = "Shutting down" if action == "shutdown" else "Restarting"
    speak(f"{verb} in 30 seconds. Say or type 'cancel shutdown' to stop it.")
    os.system(f"shutdown {flag} /t 30")
    return None  # already spoken


def cancel_shutdown():
    os.system("shutdown /a")
    return "Cancelled."


# ----------------------------------------------------------------------
# Command routing
# ----------------------------------------------------------------------

HELP_TEXT = (
    "Try things like: 'open notepad', 'search python tutorials', "
    "'weather in London', 'what's the time', 'system info', "
    "'list files in Documents', 'open file C:\\path\\to\\file.txt', "
    "'volume up', 'lock pc', 'shutdown my pc', 'hide hud', 'show hud', "
    "or just chat with me about anything."
)


def handle_command(text, history, via_voice=False):
    """Returns a reply string, or None if it already spoke its own reply."""
    t = text.strip()
    low = t.lower()

    if low in ("help", "what can you do"):
        return HELP_TEXT

    if low in ("exit", "quit", "goodbye", "bye"):
        return "__EXIT__"

    if low in ("mute", "unmute"):
        global _muted
        _muted = (low == "mute")
        return f"Voice output {'muted' if _muted else 'unmuted'}."

    if low in ("show hud", "hud on"):
        if hud is not None:
            hud.show()
            return "HUD shown."
        return "HUD isn't running."

    if low in ("hide hud", "hud off"):
        if hud is not None:
            hud.hide()
            return "HUD hidden. Say 'show hud' or clap twice to bring it back."
        return "HUD isn't running."

    m = re.match(r"^open\s+(.+)$", low)
    if m and "file" not in m.group(1).split()[0]:
        return open_app(m.group(1))

    m = re.match(r"^open file\s+(.+)$", t, re.IGNORECASE)
    if m:
        return open_file_or_folder(m.group(1))

    m = re.match(r"^(search|google)\s+(.+)$", t, re.IGNORECASE)
    if m:
        return web_search(m.group(2))

    m = re.match(r"^weather(?:\s+in)?\s*(.*)$", low)
    if m:
        return get_weather(m.group(1))

    if re.match(r"^(what'?s the )?time$", low):
        return "It's " + datetime.now().strftime("%I:%M %p") + "."

    if re.match(r"^(what'?s the )?date$|^what'?s today'?s date$", low):
        return "Today is " + datetime.now().strftime("%A, %B %d, %Y") + "."

    if low in ("system info", "battery", "cpu usage"):
        return system_status()

    m = re.match(r"^list files(?:\s+in)?\s*(.*)$", t, re.IGNORECASE)
    if m:
        return list_files(m.group(1) or ".")

    m = re.match(r"^volume\s+(up|down|mute)$", low)
    if m:
        return volume_control(m.group(1))

    if low in ("lock", "lock pc", "lock my pc", "lock computer"):
        return lock_pc()

    if "cancel" in low and "shut" in low:
        return cancel_shutdown()

    is_shutdown = re.search(r"\bshut\s*down\b", low) is not None
    is_restart = re.search(r"\brestart\b", low) is not None and not is_shutdown
    if is_shutdown or is_restart:
        action = "shutdown" if is_shutdown else "restart"
        if via_voice:
            speak(f"Say 'yes' to confirm you want to {action}.")
            confirm_text = listen(duration=4, pre_delay=0.5) or ""
            confirm = "yes" in confirm_text.lower()
        else:
            confirm = input(f"Type 'yes' to confirm you want to {action}: ").strip().lower() == "yes"

        if confirm:
            return shutdown_or_restart(action)
        return "Okay, cancelled."

    # Nothing matched -> hand off to the local AI for a conversational reply
    reply = ask_local_ai(t, history)
    history.append({"role": "user", "content": t})
    history.append({"role": "assistant", "content": reply})
    del history[: max(0, len(history) - MAX_HISTORY_TURNS * 2)]
    return reply


# ----------------------------------------------------------------------
# Clap-to-wake background listener
# ----------------------------------------------------------------------

FOLLOWUP_PROMPT = "Yes?"
READY_CLAP_TIMEOUT = 20  # seconds to wait for the "start listening" clap before giving up


def clap_wake_loop(history, stop_event):
    detector = ClapDetector(threshold=CLAP_THRESHOLD, mic_stream=mic_stream)
    print(f"(Clap twice to wake {ASSISTANT_NAME}, then clap once when you're ready to speak.)")
    greeted = False
    try:
        while not stop_event.is_set():
            heard = detector.wait_for_double_clap(stop_event)
            if not heard:
                break  # stop_event was set

            _busy.set()
            try:
                if hud is not None:
                    hud.show()
                if not greeted:
                    speak(GREETING)
                    greeted = True
                else:
                    speak(FOLLOWUP_PROMPT)

                if hud is not None:
                    hud.set_state("idle")
                    hud.set_text("Clap once when you're ready to speak...")
                print("(Clap once when you're ready to speak...)")

                ready = detector.wait_for_single_clap(stop_event, timeout=READY_CLAP_TIMEOUT)
                if not ready:
                    if hud is not None:
                        hud.set_text("")
                    continue  # timed out or stopped — go back to waiting for a double clap

                spoken = listen()
                if spoken:
                    reply = handle_command(spoken, history, via_voice=True)
                    if reply == "__EXIT__":
                        speak("Goodbye.")
                        os._exit(0)
                    elif reply is not None:
                        speak(reply)
            finally:
                _busy.clear()
    finally:
        detector.close()


# ----------------------------------------------------------------------
# Main loop
# ----------------------------------------------------------------------

def main():
    global hud, mic_stream

    print(f"=== {ASSISTANT_NAME} is online ===")
    print("Type a command, or type 'v' + Enter to speak instead. Type 'help' for examples.\n")

    try:
        mic_stream = MicStream(device=MIC_DEVICE, rate=SAMPLE_RATE)
    except Exception as e:
        print(f"WARNING: Couldn't open microphone (device={MIC_DEVICE}): {e}")
        print("Voice commands and clap-to-wake will be unavailable. Typed commands still work.")

    if HUD_ENABLED and JarvisHUD is not None:
        hud = JarvisHUD(title=ASSISTANT_NAME.upper())
        hud.show()
        hud.set_text("Type in this console, or clap twice to speak.")
        print("(HUD is fullscreen — press Esc on it to hide, switch back to this console anytime.)")
    elif HUD_ENABLED:
        print("(HUD couldn't load — hud.py missing or tkinter unavailable. Running console-only.)")

    history = []
    stop_event = threading.Event()

    if CLAP_ENABLED and mic_stream is not None:
        t = threading.Thread(target=clap_wake_loop, args=(history, stop_event), daemon=True)
        t.start()

    while True:
        try:
            raw = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not raw:
            continue

        if raw.lower() == "v":
            spoken = listen()
            if not spoken:
                continue
            raw = spoken

        reply = handle_command(raw, history)

        if reply == "__EXIT__":
            speak("Goodbye.")
            break
        if reply is not None:
            speak(reply)

    stop_event.set()
    if hud is not None:
        hud.quit()
    if mic_stream is not None:
        mic_stream.close()


if __name__ == "__main__":
    main()
