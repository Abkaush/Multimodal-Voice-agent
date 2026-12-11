import time
import numpy as np


class SimpleVAD:
    """Checks audio volume chunks to tell when speech starts and ends."""

    def __init__(self, threshold: float = 0.015, silence_limit_ms: float = 250.0) -> None:
        self.threshold = threshold
        self.silence_limit_ms = silence_limit_ms
        self.speaking = False
        self._silence_ms = 0.0

    def process_chunk(self, pcm16_bytes: bytes, sample_rate: int = 16000) -> dict:
        now_ms = time.perf_counter() * 1000.0
        samples = np.frombuffer(pcm16_bytes, dtype=np.int16).astype(np.float32) / 32768.0
        if samples.size == 0:
            return {"event": "none", "ts_ms": now_ms}

        chunk_ms = (samples.size / sample_rate) * 1000.0
        volume = float(np.sqrt(np.mean(np.square(samples))))
        has_voice = volume >= self.threshold

        if not self.speaking:
            if has_voice:
                self.speaking = True
                self._silence_ms = 0.0
                return {"event": "speech_start", "ts_ms": now_ms}
            return {"event": "none", "ts_ms": now_ms}

        if has_voice:
            self._silence_ms = 0.0
            return {"event": "none", "ts_ms": now_ms}

        self._silence_ms += chunk_ms
        if self._silence_ms >= self.silence_limit_ms:
            self.speaking = False
            self._silence_ms = 0.0
            return {"event": "speech_end", "ts_ms": now_ms}

        return {"event": "none", "ts_ms": now_ms}