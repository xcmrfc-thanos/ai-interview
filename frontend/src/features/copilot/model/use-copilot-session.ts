// Copilot 实时会话 hook：移植自 Java 版 copilot-session.js（契约 docs/api-contract.md §6）
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, API_BASE } from "@/shared/api";
import { useSmoothText } from "@/shared/hooks/use-smooth-text";
import { CONN_LABELS, type ConnStateKey } from "../lib/conn-state";
import { PcmStreamRecorder } from "../lib/audio/pcm-stream-recorder";
import {
  createTranscriptBuffer,
  type TranscriptPayload,
} from "../lib/realtime/transcript-buffer";

type StaleCheckable = {
  turn_id?: number | string | null;
  turn?: number | string | null;
  seq?: number | null;
  sequence?: number | null;
};
/** 转写事件：契约 §6 transcript_partial/final 载荷。 */
type TranscriptEvent = WsEvent &
  StaleCheckable & { text?: unknown; source?: unknown; speaker?: unknown };
import { createAnswerBuffer } from "../lib/realtime/answer-buffer";
import { createFeedScroll } from "../lib/realtime/feed-scroll";

const TARGET_SAMPLE_RATE = 16000;
const FRAME_SIZE = 1600;
/** 转写气泡 DOM 上限，超出时丢弃最早消息。 */
const MAX_TRANSCRIPT_MESSAGES = 200;
/** 约 500ms 音频队列上限（16kHz mono PCM16，100ms/帧 ≈ 3200B/帧）。 */
const WS_BUFFER_MAX_BYTES = 16000;
/** v2 帧来源码：0=混合，1=麦克风，2=系统声音。 */
const SOURCE_CODES: Record<TrackKey, number> = { microphone: 1, system: 2, mixed: 0 };

export type TrackKey = "microphone" | "system" | "mixed";
export type CaptureMode = "auto" | "local" | "remote";
type Side = "candidate" | "interviewer";

/** id 单调递增，作为列表 key：超出上限从头部裁剪时，已渲染气泡的 key 不随下标位移。 */
export type TranscriptMessage = { id: number; text: string; side: Side; name: string; time: string };

type WsEvent = Record<string, unknown> & { event: string };

// ---- 纯函数工具（不捕获组件状态，放模块作用域：hook 依赖数组无需声明它们）----

function nowTime(): string {
  const d = new Date();
  const pad = (n: number) => (n < 10 ? `0${n}` : String(n));
  return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
}

function mergeTranscriptText(base: string, next: string): string {
  const left = String(base || "").trim();
  const right = String(next || "").trim();
  if (!left) return right;
  if (!right || left.endsWith(right)) return left;
  if (right.startsWith(left)) return right;
  const longestOverlap = Math.min(left.length, right.length);
  for (let size = longestOverlap; size > 0; size -= 1) {
    if (left.slice(-size) === right.slice(0, size)) {
      return left + right.slice(size);
    }
  }
  const needsSpace = /[A-Za-z0-9]$/.test(left) && /^[A-Za-z0-9]/.test(right);
  return left + (needsSpace ? " " : "") + right;
}

function isMonotonicTranscriptUpdate(previous: string, candidate: string): boolean {
  const prev = String(previous || "").trim();
  const next = String(candidate || "").trim();
  return !prev || next === prev || next.indexOf(prev) === 0;
}

function getMicrophoneStream() {
  return navigator.mediaDevices.getUserMedia({
    audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    video: false,
  });
}

type CurrentBubble = { text: string; side: Side; name: string };
const EMPTY_CURRENT: CurrentBubble = { text: "", side: "interviewer", name: "面试官" };

function nameFor(side: Side): string {
  return side === "candidate" ? "我" : "面试官";
}

function freshSequences(): Record<TrackKey, number> {
  return { microphone: 0, system: 0, mixed: 0 };
}

/** 关闭并摘掉旧连接的回调，避免它的迟到事件影响新连接。 */
function detachSocket(ws: WebSocket | null) {
  if (!ws || ws.readyState === WebSocket.CLOSED) return;
  ws.onopen = null;
  ws.onmessage = null;
  ws.onclose = null;
  ws.onerror = null;
  ws.close();
}

export function useCopilotSession(planId: number | null) {
  const wsRef = useRef<WebSocket | null>(null);
  const mediaStreamsRef = useRef<Map<TrackKey, MediaStream>>(new Map());
  const recordersRef = useRef<Map<TrackKey, PcmStreamRecorder>>(new Map());
  /** 契约 §6：v2 帧序号每个来源独立从 0 递增（共用一个计数器会让 Flask 从第二帧起按乱序拒收）。 */
  const audioSequenceRef = useRef<Record<TrackKey, number>>(freshSequences());
  const audioProtocolRef = useRef(1);
  const wsWasConnectedRef = useRef(false);
  const wsClosedByUserRef = useRef(false);
  const sessionEndedByUserRef = useRef(false);
  const lastTranscribeAtRef = useRef(0);
  /** 已确认 final 片段前缀，与 current 合并后构成整句。 */
  const transcriptPrefixRef = useRef("");
  const messageIdRef = useRef(0);
  /** 当前气泡的同步副本：事件处理读它而不是闭包里的 state，避免 WS 回调读到连接时的旧值。 */
  const currentRef = useRef<CurrentBubble>(EMPTY_CURRENT);
  const captureModeRef = useRef<CaptureMode>("auto");
  const handleWsEventRef = useRef<(data: WsEvent) => void>(() => {});

  const [connStateKey, setConnStateKey] = useState<ConnStateKey>("idle");
  const [wsError, setWsError] = useState("");
  const [recording, setRecording] = useState(false);
  const [captureBackend, setCaptureBackend] = useState("");
  const [messages, setMessages] = useState<TranscriptMessage[]>([]);
  const [current, setCurrentState] = useState<CurrentBubble>(EMPTY_CURRENT);
  const setCurrent = useCallback((next: CurrentBubble) => {
    currentRef.current = next;
    setCurrentState(next);
  }, []);
  const [currentTime, setCurrentTime] = useState("");
  const [answerPoints, setAnswerPoints] = useState<string[]>([]);
  const [referenceAnswer, setReferenceAnswer] = useState("");
  const [answering, setAnswering] = useState(false);
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [captureMode, setCaptureMode] = useState<CaptureMode>("auto");
  const [captureStatus, setCaptureStatus] = useState("");
  const [sourceLabel, setSourceLabel] = useState("麦克风");
  const [speakerLabel, setSpeakerLabel] = useState("自动");
  const [feedPendingCount, setFeedPendingCount] = useState(0);
  const [ariaLiveMessage, setAriaLiveMessage] = useState("");
  const [sessionEndedByUser, setSessionEndedByUser] = useState(false);
  const [endedAt, setEndedAt] = useState<string | null>(null);

  // 转写气泡与参考回答做逐字平滑：底层流仍是整块到达，上屏时逐字追赶
  const smoothCurrentText = useSmoothText(current.text);
  const smoothReferenceAnswer = useSmoothText(referenceAnswer);
  /** 平滑动画尚未追平目标时为 true，驱动打字光标/流式角标 */
  const currentStreaming = smoothCurrentText.length < current.text.length;
  const referenceStreaming = answering || smoothReferenceAnswer.length < referenceAnswer.length;

  const feedRef = useRef<HTMLDivElement | null>(null);

  const displayMediaSupported = useMemo(
    () =>
      typeof window !== "undefined" &&
      window.isSecureContext &&
      !!navigator.mediaDevices?.getDisplayMedia,
    [],
  );

  const announceLive = useCallback((message: string) => {
    if (message) setAriaLiveMessage(message);
  }, []);

  const feedScroll = useMemo(
    () =>
      createFeedScroll({
        stickThresholdPx: 48,
        getFeed: () => feedRef.current,
        onPendingChange: setFeedPendingCount,
      }),
    [],
  );

  const scrollFeed = useCallback(
    (isFinal: boolean) => {
      feedScroll.onContentUpdate(isFinal);
    },
    [feedScroll],
  );

  const scrollFeedToBottom = useCallback(() => feedScroll.scrollToBottom(), [feedScroll]);
  const onFeedScroll = useCallback(() => feedScroll.onFeedScroll(), [feedScroll]);


  const markCurrentTime = useCallback(() => {
    lastTranscribeAtRef.current = Date.now();
    setCurrentTime(nowTime());
  }, []);

  const setConnState = useCallback((key: ConnStateKey) => setConnStateKey(key), []);

  const modeHintText = useCallback((m: CaptureMode) => {
    if (m === "local") return "只采集本机麦克风，全部识别为本人。";
    if (m === "remote") return "系统声音与麦克风均识别为面试官；无系统音频时回退麦克风。";
    return "系统声音=面试官（只有它会触发回答）；麦克风=本人，外放回声自动去重。未共享系统声音时，麦克风按声纹判定。建议戴耳机。";
  }, []);

  const sourceText = useCallback((s?: string | null) => {
    if (s === "display" || s === "system") return "系统声音";
    if (s === "mixed") return "混合";
    return "麦克风";
  }, []);

  const speakerText = useCallback((s?: string | null) => {
    return s === "candidate" ? "我" : s === "interviewer" ? "面试官" : "自动";
  }, []);

  const speakerForMode = useCallback((m: CaptureMode): string | null => {
    return m === "local" ? "candidate" : m === "remote" ? "interviewer" : null;
  }, []);

  const sideForSpeaker = useCallback((sp?: string | null): Side => {
    return sp === "candidate" ? "candidate" : "interviewer";
  }, []);

  const backendSourceForTrack = useCallback((trackKey: TrackKey): string => {
    if (trackKey === "microphone") return "local";
    if (trackKey === "system") return "remote";
    return "mixed";
  }, []);

  // ---- 转写文本合并与单调性（对齐 Java 版） ----

  const trimMessages = useCallback((list: TranscriptMessage[]) => {
    if (list.length > MAX_TRANSCRIPT_MESSAGES) {
      return list.slice(list.length - MAX_TRANSCRIPT_MESSAGES);
    }
    return list;
  }, []);

  /** 把当前气泡落为一条消息并清空（同步执行；updater 保持纯函数，StrictMode 下不会重复落盘）。 */
  const finalizeCurrentUtterance = useCallback(
    (completedText: string | null, side: Side) => {
      const text = String(completedText ?? currentRef.current.text ?? transcriptPrefixRef.current ?? "").trim();
      transcriptPrefixRef.current = "";
      setCurrent(EMPTY_CURRENT);
      setCurrentTime("");
      if (!text) return;
      const message: TranscriptMessage = { id: ++messageIdRef.current, text, side, name: nameFor(side), time: nowTime() };
      setMessages((list) => trimMessages([...list, message]));
      announceLive(`${nameFor(side)}：${text}`);
      scrollFeed(true);
    },
    [announceLive, scrollFeed, setCurrent, trimMessages],
  );

  /** 说话人切换：先把上一位的气泡落盘并清空共享前缀，新说话人的文字才不会拼到对方气泡里。 */
  const commitCurrentIfSpeakerChanged = useCallback(
    (nextSide: Side) => {
      const cur = currentRef.current;
      if (cur.text && cur.side !== nextSide) {
        finalizeCurrentUtterance(cur.text, cur.side);
      }
    },
    [finalizeCurrentUtterance],
  );



  const applyTranscriptUpdate = useCallback(
    (payload: { data: WsEvent; isFinal: boolean; side: Side }) => {
      const data = payload.data;
      const side = payload.side;
      commitCurrentIfSpeakerChanged(side);
      if (payload.isFinal) {
        markCurrentTime();
      } else if (Date.now() - lastTranscribeAtRef.current > 1500) {
        markCurrentTime();
      }
      if (data.source) {
        setSourceLabel(sourceText(String(data.source)));
      }
      if (data.speaker) {
        setSpeakerLabel(speakerText(String(data.speaker)));
      }
      const segmentText = String(data.text ?? "");
      if (payload.isFinal) {
        const mergedDisplay = mergeTranscriptText(currentRef.current.text, segmentText);
        transcriptPrefixRef.current = mergeTranscriptText(transcriptPrefixRef.current, mergedDisplay);
        if (side === "candidate") {
          // 后端只对面试官发 utterance_completed：本人的每段 final 直接成句，避免气泡一直挂着「转写中」
          finalizeCurrentUtterance(transcriptPrefixRef.current, side);
          return;
        }
        setCurrent({ text: transcriptPrefixRef.current, side, name: nameFor(side) });
      } else {
        const candidate = mergeTranscriptText(transcriptPrefixRef.current, segmentText);
        if (!isMonotonicTranscriptUpdate(currentRef.current.text, candidate)) {
          return;
        }
        setCurrent({ text: candidate, side, name: nameFor(side) });
      }
      scrollFeed(payload.isFinal);
    },
    [
      commitCurrentIfSpeakerChanged,
      finalizeCurrentUtterance,
      markCurrentTime,
      scrollFeed,
      setCurrent,
      sourceText,
      speakerText,
    ],
  );

  const transcriptBuffer = useMemo(
    () =>
      createTranscriptBuffer<TranscriptEvent>({
        minPartialIntervalMs: 100,
        onApply: applyTranscriptUpdate,
      }),
    [applyTranscriptUpdate],
  );

  const answerBuffer = useMemo(
    () =>
      createAnswerBuffer({
        minDeltaIntervalMs: 50,
        onAppendText: (chunk) => setReferenceAnswer((prev) => prev + chunk),
      }),
    [],
  );

  const resetRealtimeBuffers = useCallback(() => {
    transcriptPrefixRef.current = "";
    transcriptBuffer.reset();
    answerBuffer.reset();
    feedScroll.reset();
  }, [answerBuffer, feedScroll, transcriptBuffer]);

  // ---- 采集 ----


  const acquireStreams = useCallback(
    async (mode: CaptureMode): Promise<Map<TrackKey, MediaStream>> => {
      const streams = new Map<TrackKey, MediaStream>();
      if (mode === "local" || mode === "auto" || mode === "remote") {
        try {
          const media = await getMicrophoneStream();
          streams.set("microphone", media);
        } catch {
          // 麦克风被拒时继续尝试其他轨
        }
      }
      if (mode === "local") return streams;

      const ensureMixedFallback = async () => {
        if (!streams.has("microphone")) {
          try {
            const media = await getMicrophoneStream();
            streams.set("mixed", media);
          } catch {
            // 无可用音频轨
          }
        }
        return streams;
      };

      if (!navigator.mediaDevices?.getDisplayMedia) {
        if (mode === "remote") return ensureMixedFallback();
        return streams;
      }
      try {
        const displayStream = await navigator.mediaDevices.getDisplayMedia({ audio: true, video: true });
        if (displayStream.getAudioTracks().length > 0) {
          streams.set("system", new MediaStream(displayStream.getAudioTracks()));
          displayStream.getVideoTracks().forEach((track) => {
            track.stop();
          });
        } else {
          displayStream.getTracks().forEach((track) => {
            track.stop();
          });
        }
        if (mode === "remote" && !streams.has("system") && !streams.has("microphone")) {
          return ensureMixedFallback();
        }
        return streams;
      } catch {
        if (mode === "remote") return ensureMixedFallback();
        return streams;
      }
    },
    [],
  );

  const refreshCaptureStatus = useCallback(
    (mode: CaptureMode, streams: Map<TrackKey, MediaStream>) => {
      const keys = [...streams.keys()];
      const hasSystem = keys.includes("system");
      const hasMic = keys.includes("microphone");
      const hint = modeHintText(mode);
      if (hasSystem && hasMic) {
        setCaptureStatus(`${hint}（麦克风 + 系统声音）`);
        setSourceLabel("麦克风 + 系统");
      } else if (hasSystem) {
        setCaptureStatus(`${hint}（系统声音）`);
        setSourceLabel("系统声音");
      } else if (keys.includes("mixed")) {
        setCaptureStatus(`${hint}（混合麦克风，系统音频不可用）`);
        setSourceLabel("混合");
      } else {
        setCaptureStatus(
          mode === "auto"
            ? `${hint}（仅麦克风：未共享系统声音。共享会议标签页时请勾选「分享音频」，否则面试官的声音只能经麦克风识别）`
            : `${hint}（麦克风）`,
        );
        setSourceLabel("麦克风");
      }
      setSpeakerLabel(speakerText(speakerForMode(mode) ?? "auto"));
    },
    [modeHintText, speakerForMode, speakerText],
  );

  // ---- WS 发送 ----

  const wsSend = useCallback((obj: Record<string, unknown>) => {
    const ws = wsRef.current;
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify(obj));
    }
  }, []);

  const sendPcmFrame = useCallback((pcm: Int16Array, trackKey: TrackKey) => {
    const ws = wsRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    if (ws.bufferedAmount > WS_BUFFER_MAX_BYTES) {
      // 网络阻塞时丢弃音频帧，避免队列无限膨胀
      return;
    }
    if (audioProtocolRef.current >= 2) {
      const merged = new Uint8Array(8 + pcm.byteLength);
      const view = new DataView(merged.buffer);
      view.setUint8(0, 0x41);
      view.setUint8(1, 0x49);
      view.setUint8(2, 2);
      view.setUint8(3, SOURCE_CODES[trackKey] ?? 0);
      view.setUint32(4, audioSequenceRef.current[trackKey]++, true);
      merged.set(new Uint8Array(pcm.buffer, pcm.byteOffset, pcm.byteLength), 8);
      ws.send(merged.buffer);
    } else {
      ws.send(pcm.buffer);
    }
  }, []);

  /** 只停录音器、保留媒体流：断线后重连可直接复用已授权的麦克风 / 屏幕共享。 */
  const stopRecorders = useCallback(() => {
    recordersRef.current.forEach((recorder) => {
      recorder.stop();
    });
    recordersRef.current = new Map();
    setCaptureBackend("");
  }, []);

  const stopRecording = useCallback(() => {
    stopRecorders();
    mediaStreamsRef.current.forEach((stream) => {
      stream.getTracks().forEach((track) => {
        track.stop();
      });
    });
    mediaStreamsRef.current = new Map();
    setRecording(false);
    setCaptureStatus((status) => status || "");
  }, [stopRecorders]);

  const startAllRecorders = useCallback(() => {
    stopRecorders();
    if (mediaStreamsRef.current.size === 0) {
      // 例如结束会话后点「重新连接」：没有可用音频轨，不能把状态标成采集中
      setCaptureStatus("没有可用的音频轨，请点击「开始采集」重新授权");
      return Promise.resolve();
    }
    const tasks: Promise<void>[] = [];
    mediaStreamsRef.current.forEach((stream, trackKey) => {
      const recorder = new PcmStreamRecorder(stream, {
        sampleRate: TARGET_SAMPLE_RATE,
        frameSize: FRAME_SIZE,
        stopTracks: false,
        onFrameRecorded: (frameBuffer) => sendPcmFrame(new Int16Array(frameBuffer), trackKey),
        onBackend: (backend) => setCaptureBackend((prev) => (prev ? `${prev}+${backend}` : backend)),
      });
      recordersRef.current.set(trackKey, recorder);
      tasks.push(recorder.start());
    });
    return Promise.all(tasks).then(() => {
      setRecording(true);
      refreshCaptureStatus(captureModeRef.current, mediaStreamsRef.current);
    });
  }, [refreshCaptureStatus, sendPcmFrame, stopRecorders]);

  /** 用户在浏览器上点「停止共享」或拔掉麦克风：对应轨道结束，停掉它的录音器并说明后果。 */
  const handleTrackEnded = useCallback(
    (trackKey: TrackKey) => {
      if (!mediaStreamsRef.current.has(trackKey)) return;
      recordersRef.current.get(trackKey)?.stop();
      recordersRef.current.delete(trackKey);
      mediaStreamsRef.current.delete(trackKey);
      if (mediaStreamsRef.current.size === 0) {
        stopRecording();
        setWsError("音频采集已停止（共享或麦克风被关闭），请重新开始采集");
        return;
      }
      refreshCaptureStatus(captureModeRef.current, mediaStreamsRef.current);
      if (trackKey === "system") {
        setCaptureStatus("系统声音共享已停止：面试官的提问不会再被识别。请停止采集后重新开始，并共享带音频的标签页。");
      }
    },
    [refreshCaptureStatus, stopRecording],
  );

  // ---- WS 事件处理 ----

  const handleTranscriptEvent = useCallback(
    (data: WsEvent) => {
      const transcript = data as TranscriptEvent;
      const side = sideForSpeaker(
        transcript.speaker ? String(transcript.speaker) : "interviewer",
      );
      const payload: TranscriptPayload<TranscriptEvent> = {
        data: transcript,
        isFinal: transcript.event === "transcript_final",
        side,
      };
      if (payload.isFinal) {
        transcriptBuffer.pushFinal(payload);
      } else {
        transcriptBuffer.pushPartial(payload);
      }
    },
    [sideForSpeaker, transcriptBuffer],
  );

  const handleUtteranceCompleted = useCallback(
    (data: WsEvent) => {
      const side = sideForSpeaker(data.speaker ? String(data.speaker) : "interviewer");
      commitCurrentIfSpeakerChanged(side);
      const completed = mergeTranscriptText(
        mergeTranscriptText(transcriptPrefixRef.current, currentRef.current.text),
        String(data.text ?? ""),
      );
      finalizeCurrentUtterance(completed, side);
      if (side === "interviewer") {
        setAnswering(true);
        setAnswerPoints(["正在生成回答…"]);
        setReferenceAnswer("正在组织参考回答…");
      }
    },
    [commitCurrentIfSpeakerChanged, finalizeCurrentUtterance, sideForSpeaker],
  );

  const handleWsEvent = useCallback(
    (data: WsEvent) => {
      switch (data.event) {
        case "transcript_partial":
        case "transcript_final":
          handleTranscriptEvent(data);
          break;
        case "utterance_completed":
          handleUtteranceCompleted(data);
          break;
        case "speaker_changed": {
          if (data.speaker) {
            setSpeakerLabel(speakerText(String(data.speaker)));
            commitCurrentIfSpeakerChanged(sideForSpeaker(String(data.speaker)));
          }
          if (data.source) {
            setSourceLabel(sourceText(String(data.source)));
          }
          break;
        }
        case "started":
        case "reconnected": {
          if (data.audio_protocol) {
            audioProtocolRef.current = Number(data.audio_protocol);
          }
          audioSequenceRef.current = freshSequences();
          setConnState("connected");
          startAllRecorders().catch((err: Error) => {
            setWsError(`采集启动失败: ${err.message || err}`);
          });
          break;
        }
        case "ending":
          setConnState("ending");
          break;
        case "paused":
          setConnState("paused");
          break;
        case "resumed":
          setConnState("connected");
          break;
        case "ended":
          setConnState("ended");
          setEndedAt(new Date().toISOString());
          break;
        case "answer_queued":
          setAnswering(true);
          break;
        case "answer_started":
          answerBuffer.reset();
          setAnswering(true);
          setAnswerPoints([]);
          setReferenceAnswer("");
          if (Array.isArray(data.answer_points)) {
            setAnswerPoints((data.answer_points as unknown[]).map(String));
          }
          break;
        case "answer_delta":
          if (data.text) {
            answerBuffer.pushDelta(String(data.text));
          }
          break;
        case "answer_completed":
          answerBuffer.flushNow();
          setAnswering(false);
          if (Array.isArray(data.answer_points) && (data.answer_points as unknown[]).length) {
            setAnswerPoints((data.answer_points as unknown[]).map(String));
          }
          if (typeof data.reference_answer === "string") {
            setReferenceAnswer(String(data.reference_answer));
          }
          break;
        case "error": {
          const msg = String(data.message ?? data.text ?? "错误");
          setWsError(msg);
          announceLive(`连接错误：${msg}`);
          break;
        }
        default:
          break;
      }
    },
    [
      announceLive,
      answerBuffer,
      commitCurrentIfSpeakerChanged,
      handleTranscriptEvent,
      handleUtteranceCompleted,
      setConnState,
      sideForSpeaker,
      sourceText,
      speakerText,
      startAllRecorders,
    ],
  );

  useEffect(() => {
    handleWsEventRef.current = handleWsEvent;
  }, [handleWsEvent]);

  // ---- 连接与会话 ----

  const connectWs = useCallback(
    (sid: number, mode: CaptureMode) => {
      setConnState("connecting");
      resetRealtimeBuffers();
      // 分离部署：VITE_API_BASE 指后端时 WS 直连后端；同源部署走当前 host
      const wsBase = API_BASE
        ? `${API_BASE.replace(/^http/, "ws")}/ws/copilot`
        : `${location.protocol === "https:" ? "wss://" : "ws://"}${location.host}/ws/copilot`;
      // 只保留一条连接：旧连接摘掉回调后关闭，否则两个 started 会启动两套录音器、同一段音频发两遍
      detachSocket(wsRef.current);
      const ws = new WebSocket(wsBase);
      wsRef.current = ws;
      ws.onopen = () => {
        wsWasConnectedRef.current = true;
        wsClosedByUserRef.current = false;
        audioSequenceRef.current = freshSequences();
        setConnState("connecting");
        const sources = [...mediaStreamsRef.current.keys()].map(backendSourceForTrack);
        wsSend({
          event: "copilot_start",
          session_id: sid,
          mode,
          speaker: speakerForMode(mode),
          sources: sources.length ? sources : ["mixed"],
        });
      };
      ws.onmessage = (event) => {
        try {
          // 经 ref 调用最新的处理函数：直接闭包会在整条连接生命周期里读到连接建立时的旧状态
          handleWsEventRef.current(JSON.parse(event.data as string));
        } catch {
          // 忽略无法解析的帧
        }
      };
      ws.onclose = () => {
        setConnState("ended");
        if (wsWasConnectedRef.current && !wsClosedByUserRef.current) {
          // 停录音器但保留媒体流：重连后无需重新授权；recording=false 让「重新连接」按钮可见
          stopRecorders();
          setRecording(false);
          setWsError("连接已断开，可点击「重新连接」恢复");
        }
      };
      ws.onerror = () => {
        setWsError("WebSocket 连接失败");
        announceLive("WebSocket 连接失败");
      };
    },
    [announceLive, backendSourceForTrack, resetRealtimeBuffers, setConnState, speakerForMode, stopRecorders, wsSend],
  );

  const createSession = useCallback(async () => {
    if (!planId) return;
    setSessionEndedByUser(false);
    setEndedAt(null);
    try {
      const data = await api.post<{
        session: { session_id: number };
        warning?: { code: string; message: string };
      }>("/api/copilot/sessions", { plan_id: planId });
      const sid = data.session.session_id;
      setSessionId(sid);
      if (data.warning) {
        announceLive(data.warning.message);
      }
      connectWs(sid, captureMode);
    } catch (err) {
      setWsError(err instanceof Error ? err.message : "创建会话失败");
    }
  }, [announceLive, captureMode, connectWs, planId]);

  const reconnect = useCallback(() => {
    setWsError("");
    if (!sessionId) return;
    connectWs(sessionId, captureMode);
  }, [captureMode, connectWs, sessionId]);

  const beginCapture = useCallback(async () => {
    if (!navigator.mediaDevices?.getUserMedia) {
      setWsError("当前浏览器不支持麦克风采集");
      return;
    }
    if (wsRef.current?.readyState === WebSocket.CONNECTING) {
      return; // 连接建立中，避免重复点击建出第二条连接
    }
    try {
      const streams = await acquireStreams(captureMode);
      if (streams.size === 0) {
        throw new Error("未能获取任何音频轨");
      }
      streams.forEach((stream, trackKey) => {
        stream.getTracks().forEach((track) => {
          track.addEventListener("ended", () => handleTrackEnded(trackKey), { once: true });
        });
      });
      mediaStreamsRef.current = streams;
      refreshCaptureStatus(captureMode, streams);
      if (!sessionId) {
        await createSession();
        return;
      }
      if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
        connectWs(sessionId, captureMode);
        return;
      }
      await startAllRecorders();
    } catch (err) {
      stopRecording();
      setWsError(`无法开始采集: ${err instanceof Error ? err.message : err}`);
    }
  }, [
    acquireStreams,
    captureMode,
    connectWs,
    createSession,
    handleTrackEnded,
    refreshCaptureStatus,
    sessionId,
    startAllRecorders,
    stopRecording,
  ]);

  const toggleRecording = useCallback(() => {
    if (recording) {
      stopRecording();
      return;
    }
    void beginCapture();
  }, [beginCapture, recording, stopRecording]);

  const onCaptureModeChange = useCallback(
    (mode: CaptureMode) => {
      setCaptureMode(mode);
      captureModeRef.current = mode;
      const cur = currentRef.current;
      if (cur.text) finalizeCurrentUtterance(cur.text, cur.side);
      refreshCaptureStatus(mode, mediaStreamsRef.current);
      const speaker = speakerForMode(mode);
      if (sessionId && wsRef.current?.readyState === WebSocket.OPEN) {
        wsSend({ event: "copilot_set_speaker", session_id: sessionId, speaker });
      }
      if (recording) {
        setCaptureStatus(`已切换模式（采集不中断）：${modeHintText(mode)}`);
      }
    },
    [finalizeCurrentUtterance, modeHintText, recording, refreshCaptureStatus, sessionId, speakerForMode, wsSend],
  );

  const endSession = useCallback(() => {
    stopRecording();
    const cur = currentRef.current;
    if (cur.text) finalizeCurrentUtterance(cur.text, cur.side);
    resetRealtimeBuffers();
    sessionEndedByUserRef.current = true;
    setSessionEndedByUser(true);
    if (sessionId) {
      wsClosedByUserRef.current = true;
      wsSend({ event: "copilot_end", session_id: sessionId });
    }
    setConnState("ended");
  }, [finalizeCurrentUtterance, resetRealtimeBuffers, sessionId, setConnState, stopRecording, wsSend]);

  // 卸载时释放全部媒体资源（对齐 U5 资源清理）
  useEffect(() => {
    return () => {
      recordersRef.current.forEach((recorder) => {
        recorder.stop();
      });
      recordersRef.current = new Map();
      mediaStreamsRef.current.forEach((stream) => {
        stream.getTracks().forEach((track) => {
          track.stop();
        });
      });
      mediaStreamsRef.current = new Map();
      wsClosedByUserRef.current = true;
      detachSocket(wsRef.current);
      wsRef.current = null;
    };
  }, []);

  return {
    connState: CONN_LABELS[connStateKey],
    connStateKey,
    wsError,
    recording,
    captureBackend,
    messages,
    current: { ...current, text: smoothCurrentText },
    currentTime,
    answerPoints,
    referenceAnswer: smoothReferenceAnswer,
    referenceStreaming,
    currentStreaming,
    answering,
    sessionId,
    captureMode,
    captureStatus,
    sourceLabel,
    speakerLabel,
    feedRef,
    feedPendingCount,
    onFeedScroll,
    scrollFeedToBottom,
    ariaLiveMessage,
    displayMediaSupported,
    sessionEndedByUser,
    endedAt,
    onCaptureModeChange,
    toggleRecording,
    endSession,
    reconnect,
    createSession,
  };
}
