"""麦克风回声过滤：外放时麦克风会再录一遍面试官的声音（会议软件的声音不在浏览器回声消除范围内）。

系统声音已经是面试官的权威来源，所以麦克风上与近期系统声音高度重合的转写视为回声丢弃，
避免面试官的话以「我」的身份重复出现。与 Java copilot/EchoFilter 同一算法、同一阈值。
"""

import re
import threading
import time

WINDOW_SECONDS = 15.0
MIN_CHARS = 4
OVERLAP_THRESHOLD = 0.6
_STRIP = re.compile(r"[\s\W_]+", re.UNICODE)


def normalize(text):
    return _STRIP.sub("", str(text or "")).lower()


def _bigrams(text):
    return {text[i:i + 2] for i in range(len(text) - 1)} if len(text) > 1 else {text}


class EchoFilter:
    def __init__(self, window_seconds=WINDOW_SECONDS, clock=time.monotonic):
        self.window = window_seconds
        self.clock = clock
        self._finals = []  # [(时间, 规范化文本)]
        self._partial = ("", 0.0)
        self._lock = threading.Lock()

    def record_system(self, text, is_final):
        value = normalize(text)
        if not value:
            return
        now = self.clock()
        with self._lock:
            if is_final:
                self._finals.append((now, value))
                self._partial = ("", 0.0)
            else:
                self._partial = (value, now)
            self._finals = [(ts, t) for ts, t in self._finals if now - ts <= self.window]

    def is_echo(self, text):
        value = normalize(text)
        if len(value) < MIN_CHARS:
            return False
        now = self.clock()
        with self._lock:
            corpus = [t for ts, t in self._finals if now - ts <= self.window]
            partial, ts = self._partial
            if partial and now - ts <= self.window:
                corpus.append(partial)
        if not corpus:
            return False
        reference = set()
        for item in corpus:
            reference |= _bigrams(item)
        grams = _bigrams(value)
        return len(grams & reference) / len(grams) >= OVERLAP_THRESHOLD
