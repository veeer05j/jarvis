"""
Clap detector for JARVIS's wake-up trigger.

Reads from a single continuously-open MicStream (see audio_stream.py)
rather than opening/closing the microphone repeatedly — that approach
was slow enough to miss short sounds like claps. Detects two amplitude
spikes ("claps") within CLAP_WINDOW seconds of each other.
"""

import time

POLL_SECONDS = 0.1      # how often we check for a new peak
CLAP_WINDOW = 1.2       # max seconds between the two claps
CLAP_COOLDOWN = 0.25    # ignore re-triggers within this long after a clap


class ClapDetector:
    def __init__(self, threshold, mic_stream):
        self.threshold = threshold
        self.mic_stream = mic_stream
        self._clap_times = []

    def wait_for_double_clap(self, stop_event):
        """Blocks (polling) until two claps are heard, or stop_event is set."""
        self._clap_times.clear()
        while not stop_event.is_set():
            peak = self.mic_stream.get_peak_and_reset()
            if peak > self.threshold:
                now = time.time()
                self._clap_times = [t for t in self._clap_times if now - t < CLAP_WINDOW]
                if not self._clap_times or now - self._clap_times[-1] > CLAP_COOLDOWN:
                    self._clap_times.append(now)
                if len(self._clap_times) >= 2:
                    self._clap_times.clear()
                    return True
            time.sleep(POLL_SECONDS)
        return False

    def wait_for_single_clap(self, stop_event, timeout=None):
        """Blocks (polling) until one clap is heard, stop_event is set, or timeout elapses.
        Returns True if a clap was heard, False otherwise."""
        start = time.time()
        # Drain any stale peak so a leftover echo of the wake-claps doesn't
        # immediately count as this single clap.
        self.mic_stream.get_peak_and_reset()
        while not stop_event.is_set():
            peak = self.mic_stream.get_peak_and_reset()
            if peak > self.threshold:
                return True
            if timeout is not None and (time.time() - start) > timeout:
                return False
            time.sleep(POLL_SECONDS)
        return False

    def close(self):
        pass


def calibrate(seconds=10):
    """Prints live mic volume so you can pick a good CLAP_THRESHOLD."""
    from audio_stream import MicStream

    # Match these to your MIC_DEVICE / SAMPLE_RATE in jarvis.py
    DEVICE = 9
    RATE = 48000

    print(f"Calibrating for {seconds}s — clap a few times and watch the numbers.")
    print("Pick a CLAP_THRESHOLD in jarvis.py comfortably above your room noise")
    print("but below your clap peaks.\n")

    mic = MicStream(device=DEVICE, rate=RATE)
    try:
        start = time.time()
        while time.time() - start < seconds:
            time.sleep(0.2)
            vol = mic.get_peak_and_reset()
            bar = "#" * min(60, vol // 50)
            print(f"volume: {vol:5d} {bar}")
    finally:
        mic.close()


if __name__ == "__main__":
    calibrate()
