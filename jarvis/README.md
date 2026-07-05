# JARVIS — Local Voice/Text PC Assistant (Windows)

A JARVIS-style assistant that runs entirely on your own machine — no
subscriptions, no API keys, no cloud AI billing. It can chat with you using
a local AI model, control your PC (open apps, search the web, check
weather, system stats, files, volume, lock/shutdown/restart), and now
greets you with a **full-screen animated arc-reactor style interface**,
like something out of Iron Man.

**Clap twice** and it wakes up, shows the HUD, and greets you — "Hello
Veer, how may I assist you today?" — then listens for your command.

## The visual HUD

When you run `jarvis.py`, a full-screen, semi-transparent, always-on-top
window appears with pulsing rings and rotating spokes around a glowing
"JARVIS" core. Its color and label change with what's happening:

- **Blue** — idle, waiting for a command
- **Cyan** — listening to you
- **Yellow** — processing / thinking
- **Green** — speaking its response (shown as on-screen subtitle text too)

**Press `Esc`** while the HUD is focused to hide it and get your full
desktop back — the console keeps running underneath. Bring it back any
time by typing `show hud`, or just clap twice.

If you'd rather skip the visual entirely and run console-only, set
`HUD_ENABLED = False` near the top of `jarvis.py`.

## How it works

- **The "brain"**: [Ollama](https://ollama.com) runs a real open-source AI
  model (like Llama 3.2) locally on your PC for free. JARVIS talks to it
  over a local connection — nothing leaves your machine.
- **Voice in**: your microphone + Google's free speech-to-text (via the
  `SpeechRecognition` library) — no signup needed, though it does need a
  brief internet connection per phrase. Audio is captured with
  `sounddevice` (installs with a plain `pip install`, no compiler needed).
- **Voice out**: `pyttsx3`, which uses Windows' built-in text-to-speech —
  fully offline.
- **Clap-to-wake**: your mic's volume is polled in short bursts; two claps
  within about a second trigger the greeting + a voice command.

## Setup

### 1. Install Ollama and pull a model

1. Download and install Ollama from https://ollama.com (Windows installer).
2. Open a terminal (PowerShell) and run:
   ```
   ollama pull llama3.2
   ```
   This downloads the model once (a few GB). Smaller/faster option:
   `ollama pull llama3.2:1b`. If you use a different model, update
   `OLLAMA_MODEL` near the top of `jarvis.py` to match.
3. Ollama runs as a background service after install — you don't need to
   manually start it, but if commands fail with a connection error, run
   `ollama serve` in a terminal and leave it open.

### 2. Install Python dependencies

In VS Code's terminal, inside your project folder with your virtual
environment activated:
```
pip install -r requirements.txt
```
This should install cleanly with no compiler needed.

### 3. Run it

```
python jarvis.py
```

You'll see:
```
=== Jarvis is online ===
Type a command, or type 'v' + Enter to speak instead. Type 'help' for examples.
(Clap twice to wake Jarvis.)
You:
```

## Using it

- **Type** a command and press Enter.
- **Type `v`** and press Enter, then speak — it'll transcribe and run your command.
- **Clap twice** near your mic — it greets you by name and listens for a command automatically.
- **Type `mute` / `unmute`** to turn spoken responses on/off (text replies always show).
- **Type `hide hud` / `show hud`**, or press `Esc` on the HUD window, to toggle the full-screen visual.
- **Type `help`** for example commands.
- **Type `exit`** to quit.

### Example commands
- `open notepad` / `open chrome` / `open vs code`
- `search best pizza near me`
- `weather in London`
- `what's the time`
- `system info`
- `list files in Documents`
- `open file C:\Users\YourName\Desktop\notes.txt`
- `volume up` / `volume down` / `volume mute`
- `lock pc`
- `shutdown my pc` (asks you to confirm, then gives a 30-second countdown — say/type `cancel shutdown` to stop it)
- Anything else → goes to the local AI for a normal conversational reply.

## Customizing

- **Your name / greeting**: edit `USER_NAME` and `GREETING` near the top of `jarvis.py`.
- **Apps**: edit `apps_config.py` to add your own programs. Full paths work
  for anything not on your Windows PATH.
- **AI model**: change `OLLAMA_MODEL` in `jarvis.py` to any model you've
  pulled with Ollama (`ollama list` shows what you have).
- **Microphone device**: this is pre-set to `MIC_DEVICE = 9` at `SAMPLE_RATE
  = 48000` in `jarvis.py` (and matching values in `clap_listener.py`),
  tuned for a laptop with an Intel Smart Sound Array mic over WASAPI. If
  you move this to a different PC and voice stops working, find your mic's
  device index and native rate with:
  ```
  python -c "import sounddevice as sd; print(sd.query_devices())"
  ```
  Look for the line marked `>` (your default input device), note its
  index number, then check its native rate with:
  ```
  python -c "import sounddevice as sd; print(sd.query_devices(INDEX))"
  ```
  (swap `INDEX` for the number) — use the `default_samplerate` shown.
  Update `MIC_DEVICE` and `SAMPLE_RATE` in `jarvis.py`, and `DEVICE` and
  `RATE` in `clap_listener.py`, to match.
- **Clap sensitivity**: run `python clap_listener.py` on its own — it
  prints live microphone volume so you can see typical background noise
  vs. a clap's peak. Set `CLAP_THRESHOLD` in `jarvis.py` somewhere between
  the two. If claps aren't triggering, lower the threshold; if it triggers
  on background noise, raise it.
- **Disable clap-to-wake**: set `CLAP_ENABLED = False` in `jarvis.py` if you
  just want typed/`v` voice control without background mic polling.

## Troubleshooting

- **"I can't reach the local AI model"** — Ollama isn't running, or the
  model name doesn't match. Run `ollama serve` in a terminal, and confirm
  `ollama list` shows the model referenced by `OLLAMA_MODEL`.
- **PyAudio fails to install** — you shouldn't hit this anymore; JARVIS
  uses `sounddevice` for microphone access, which doesn't need a compiler.
- **Voice/clap detection captures silence (volume always 0)** — this
  usually means the wrong audio backend is selected for your mic. See
  "Microphone device" above to find and set the correct device index.
- **Clap never triggers, or triggers constantly** — run
  `python clap_listener.py` to calibrate and adjust `CLAP_THRESHOLD`.
- **Voice commands and clap detection seem to interfere with each other**
  — they share the microphone by taking short turns; if you clap right as
  you're using the typed `v` voice command, one might miss the other.
  This is a minor, expected trade-off of sharing one mic between two
  listeners.
- **`shutdown`/`restart` doesn't work** — some managed/work PCs restrict
  this via group policy; it should work fine on a personal PC.
