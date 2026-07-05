"""
Full-screen JARVIS-style visual HUD.

Runs in its own background thread with its own Tkinter event loop, so it
doesn't block the console input loop or the clap-listener thread in
jarvis.py. Communicate with it only through the public methods below
(show, hide, set_state, set_text, quit) — never touch its internals from
another thread directly, since Tkinter itself isn't thread-safe.

Controls (while the HUD window is focused):
- Esc  -> hide the HUD (drops back to your desktop; console keeps running)
"""

import math
import time
import queue
import threading
import tkinter as tk

STATE_COLORS = {
    "idle": "#1f9dff",
    "listening": "#00e5c8",
    "processing": "#ffcc33",
    "speaking": "#59ff8f",
}

STATE_LABELS = {
    "idle": "JARVIS — awaiting your command",
    "listening": "LISTENING...",
    "processing": "PROCESSING...",
    "speaking": "SPEAKING",
}


class JarvisHUD:
    def __init__(self, title="JARVIS"):
        self._queue = queue.Queue()
        self._title = title
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        self._ready.wait(timeout=5)

    # ---------------- public, thread-safe API ----------------

    def show(self):
        self._queue.put(("show", None))

    def hide(self):
        self._queue.put(("hide", None))

    def set_state(self, state):
        self._queue.put(("state", state))

    def set_text(self, text):
        self._queue.put(("text", text))

    def quit(self):
        self._queue.put(("quit", None))

    # ---------------- internal (GUI thread only) ----------------

    def _run(self):
        self.root = tk.Tk()
        self.root.title(self._title)
        self.root.attributes("-fullscreen", True)
        self.root.attributes("-topmost", True)
        try:
            self.root.attributes("-alpha", 0.90)  # slight see-through
        except tk.TclError:
            pass
        self.root.configure(bg="black")
        self.root.bind("<Escape>", lambda e: self.root.withdraw())

        self.canvas = tk.Canvas(self.root, bg="black", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        self.state = "idle"
        self.subtitle = ""
        self.angle = 0.0

        self._ready.set()
        self._poll_queue()
        self._animate()
        self.root.mainloop()

    def _poll_queue(self):
        try:
            while True:
                cmd, payload = self._queue.get_nowait()
                if cmd == "show":
                    self.root.deiconify()
                elif cmd == "hide":
                    self.root.withdraw()
                elif cmd == "state":
                    self.state = payload
                elif cmd == "text":
                    self.subtitle = payload
                elif cmd == "quit":
                    self.root.destroy()
                    return
        except queue.Empty:
            pass
        self.root.after(50, self._poll_queue)

    def _animate(self):
        self._draw()
        self.angle = (self.angle + 1.5) % 360
        self.root.after(30, self._animate)

    def _draw(self):
        c = self.canvas
        c.delete("all")
        w = self.root.winfo_width() or self.root.winfo_screenwidth()
        h = self.root.winfo_height() or self.root.winfo_screenheight()
        cx, cy = w // 2, h // 2

        color = STATE_COLORS.get(self.state, "#1f9dff")
        pulse = (math.sin(time.time() * 3) + 1) / 2  # 0..1

        # Outer concentric rings, gently pulsing
        base_r = min(w, h) * 0.11
        for i in range(3):
            r = base_r + i * (base_r * 0.35) + pulse * 10
            width = 3 if i == 0 else 1
            c.create_oval(cx - r, cy - r, cx + r, cy + r, outline=color, width=width)

        # Rotating spokes, arc-reactor style
        spoke_count = 16
        for i in range(spoke_count):
            a = math.radians(self.angle + i * (360 / spoke_count))
            r1 = base_r * 1.35
            r2 = base_r * 1.65
            x1, y1 = cx + math.cos(a) * r1, cy + math.sin(a) * r1
            x2, y2 = cx + math.cos(a) * r2, cy + math.sin(a) * r2
            c.create_line(x1, y1, x2, y2, fill=color, width=2)

        # Counter-rotating thin ring of tick marks
        tick_count = 60
        for i in range(tick_count):
            a = math.radians(-self.angle * 1.7 + i * (360 / tick_count))
            r1 = base_r * 1.9
            r2 = base_r * 1.98
            x1, y1 = cx + math.cos(a) * r1, cy + math.sin(a) * r1
            x2, y2 = cx + math.cos(a) * r2, cy + math.sin(a) * r2
            c.create_line(x1, y1, x2, y2, fill=color, width=1)

        # Core label
        c.create_text(cx, cy, text=self._title, fill=color,
                       font=("Consolas", int(base_r * 0.32), "bold"))

        # State label just below the rings
        state_label = STATE_LABELS.get(self.state, "")
        c.create_text(cx, cy + base_r * 2.3, text=state_label, fill=color,
                       font=("Consolas", 18, "bold"))

        # Subtitle (what was heard / the response text), word-wrapped
        if self.subtitle:
            c.create_text(cx, cy + base_r * 2.3 + 40, text=self.subtitle,
                           fill="white", font=("Consolas", 14),
                           width=int(w * 0.6))

        # Hint text, bottom corner
        c.create_text(20, h - 20, anchor="sw",
                       text="Esc to hide", fill="#555555",
                       font=("Consolas", 10))


if __name__ == "__main__":
    # Standalone demo: cycles through states so you can preview the look.
    hud = JarvisHUD()
    hud.show()
    demo_states = ["idle", "listening", "processing", "speaking"]
    i = 0
    try:
        while True:
            hud.set_state(demo_states[i % len(demo_states)])
            hud.set_text(f"Demo state: {demo_states[i % len(demo_states)]}")
            i += 1
            time.sleep(2.5)
    except KeyboardInterrupt:
        hud.quit()
