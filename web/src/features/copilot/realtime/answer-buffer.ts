// 回答流 delta 批处理：文本 ≤20Hz rAF 合并追加。
// delta 只含参考回答文本；要点经 answer_started/answer_completed 下发，
// 不能按首字符 "[" 猜测为要点 JSON（会把 "[1]…" 之类的正文片段吞掉并覆盖要点）。
export function createAnswerBuffer(options: {
  minDeltaIntervalMs?: number;
  onAppendText: (chunk: string) => void;
}) {
  const minInterval = options.minDeltaIntervalMs ?? 50;
  let pendingText = "";
  let rafId = 0;
  let lastFlushAt = 0;

  function flush() {
    rafId = 0;
    if (!pendingText) return;
    const now = Date.now();
    if (now - lastFlushAt < minInterval) {
      scheduleFlush();
      return;
    }
    lastFlushAt = now;
    const chunk = pendingText;
    pendingText = "";
    options.onAppendText(chunk);
  }

  function scheduleFlush() {
    if (!rafId) {
      rafId = requestAnimationFrame(flush);
    }
  }

  return {
    pushDelta(text: string) {
      if (!text) return;
      pendingText += text;
      scheduleFlush();
    },
    flushNow() {
      if (rafId) {
        cancelAnimationFrame(rafId);
        rafId = 0;
      }
      if (pendingText) {
        options.onAppendText(pendingText);
        pendingText = "";
      }
    },
    reset() {
      if (rafId) {
        cancelAnimationFrame(rafId);
        rafId = 0;
      }
      pendingText = "";
      lastFlushAt = 0;
    },
  };
}
