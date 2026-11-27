import { useEffect, useRef } from "react";

/**
 * active 期间按退避间隔轮询（initialMs 起，每次 ×factor，封顶 maxMs）。
 * 标签页隐藏时暂停，回到前台立即刷新一次再继续；active 变 false 即停止。
 * 只依赖 active：轮询结果触发的重渲染不会重置退避节奏。
 */
export function useBackoffPoll(
  active: boolean,
  poll: () => void,
  { initialMs = 2000, maxMs = 10000, factor = 1.5 } = {},
) {
  const pollRef = useRef(poll);
  useEffect(() => {
    pollRef.current = poll;
  }, [poll]);

  useEffect(() => {
    if (!active) return;
    let delay = initialMs;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const schedule = () => {
      timer = setTimeout(tick, delay);
    };
    const tick = () => {
      timer = undefined;
      if (document.hidden) return; // 由 visibilitychange 恢复
      pollRef.current();
      delay = Math.min(maxMs, delay * factor);
      schedule();
    };
    const onVisibility = () => {
      if (!document.hidden && timer === undefined) {
        pollRef.current();
        schedule();
      }
    };

    document.addEventListener("visibilitychange", onVisibility);
    schedule();
    return () => {
      if (timer !== undefined) clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [active, initialMs, maxMs, factor]);
}
