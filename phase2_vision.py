from collections import deque
from dataclasses import dataclass
import time
import numpy as np


@dataclass
class FrameItem:
    frame_id: int
    ts_ms: float
    diff: float


class SmartFrameBuffer:
    """Keeps up to `max_frames` recent frames and skips tiny/boring changes."""

    def __init__(self, max_frames: int = 4, min_change: float = 0.04) -> None:
        self.min_change = min_change
        self.frames: deque[FrameItem] = deque(maxlen=max_frames)
        self._prev_small: np.ndarray | None = None
        self._count = 0

    def add_frame(self, rgb_image: np.ndarray) -> bool:
        now_ms = time.perf_counter() * 1000.0
        # Shrink to 32x32 so comparing frames is super fast
        small = rgb_image[:: max(1, rgb_image.shape[0] // 32), :: max(1, rgb_image.shape[1] // 32)].astype(
            np.float32
        ) / 255.0

        diff = 1.0 if self._prev_small is None else float(np.mean(np.abs(small - self._prev_small)))
        if diff < self.min_change and len(self.frames) > 0:
            return False

        self._count += 1
        self._prev_small = small
        self.frames.append(FrameItem(frame_id=self._count, ts_ms=now_ms, diff=diff))
        return True