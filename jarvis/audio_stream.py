"""
A single continuously-open microphone stream, shared by both the
clap detector and the voice-command recorder. This avoids the overhead
(and audio gaps) of repeatedly opening/closing the mic device, which is
slow enough on some systems to miss short sounds like claps entirely.
"""

import time
import threading
import collections

import numpy as np
import sounddevice as sd


class MicStream:
    def __init__(self, device, rate, buffer_seconds=10):
        self.device = device
        self.rate = rate
        self._lock = threading.Lock()
        self._buffer = collections.deque(maxlen=int(rate * buffer_seconds))
        self._peak_since_check = 0
        self._suppress_until = 0.0

        self._stream = sd.InputStream(
            samplerate=rate, channels=1, dtype="int16",
            device=device, callback=self._callback,
        )
        self._stream.start()

    def _callback(self, indata, frames, time_info, status):
        samples = indata[:, 0]
        with self._lock:
            self._buffer.extend(samples.tolist())
            if samples.size:
                m = int(np.abs(samples).max())
                if m > self._peak_since_check:
                    self._peak_since_check = m

    def suppress(self, seconds):
        """Ignore mic peaks for the next `seconds` — used right after JARVIS
        speaks, so it doesn't mistake its own voice (picked up by the mic
        from the speakers) for a clap."""
        with self._lock:
            self._suppress_until = time.time() + seconds
            self._peak_since_check = 0

    def get_peak_and_reset(self):
        """Loudest sample seen since the last call to this method.
        Returns 0 while a suppression window (see suppress()) is active."""
        with self._lock:
            if time.time() < self._suppress_until:
                self._peak_since_check = 0
                return 0
            p = self._peak_since_check
            self._peak_since_check = 0
            return p

    def get_last_seconds(self, seconds):
        """Returns up to the last `seconds` of audio as an int16 numpy array."""
        n = int(seconds * self.rate)
        with self._lock:
            data = list(self._buffer)[-n:]
        return np.array(data, dtype=np.int16)

    def clear(self):
        with self._lock:
            self._buffer.clear()
            self._peak_since_check = 0

    def close(self):
        self._stream.stop()
        self._stream.close()