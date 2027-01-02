import { useCallback, useEffect, useRef, useState } from "react";
import { useI18n } from "../i18n";
import type { MessageKey } from "../i18n/messages";
import { Card } from "../components/Primitives";
import { IconBook, IconCamera, IconGlobe, IconMic, IconSpark, IconVolume } from "../components/Icons";
import {
  api,
  type GlassLiveAudioDevices,
  type GlassLiveStatus,
  type GlassLiveUsage,
  type TalkEntry,
} from "../api/client";
import { errorWords } from "../components/errorWords";

interface TalkMessage {
  /** Who said it. */
  role: "user" | "assistant";
  /** The words. */
  text: string;
  /** The picture of the glasses that was put into the talk. */
  image?: string;
  /** Channel badge for unified chat. */
  mode?: TalkEntry["mode"];
  /** Trigger badge (manual / wakeword / remote). */
  trigger?: TalkEntry["trigger"];
}

/**
 * Why the voice of the glasses did not come.
 *
 * The glasses sleep, and a sleeping pair of glasses does not answer.
 * The raw error of the Bluetooth is a timeout, which tells the user
 * nothing, so it is put into plain words.
 */
function theReason(
  t: (key: MessageKey) => string,
  error: string | undefined
): string {
  const raw = String(error ?? "");
  if (/timed out|may be off|not found|no device|unreachable/i.test(raw)) {
    return t("chat.glassesAsleep");
  }
  return raw || t("chat.noGlassesVoice");
}

export function ChatSection({
  notify,
}: {
  notify: (message: string, tone: "ok" | "error") => void;
}) {
  const { t, language } = useI18n();
  const [messages, setMessages] = useState<TalkMessage[]>([]);
  const [text, setText] = useState("");
  const [image, setImage] = useState("");
  const [visionMode, setVisionMode] = useState<"auto" | "ble" | "wifi">("auto");
  const [speak, setSpeak] = useState<boolean>(() => {
    try {
      const saved = window.localStorage.getItem("mivibe.chat.speak");
      return saved === null ? true : saved === "1";
    } catch {
      return true;
    }
  });
  const [busy, setBusy] = useState(false);
  const [listening, setListening] = useState(false);
  const [liveStatus, setLiveStatus] = useState<GlassLiveStatus | null>(null);
  const [liveUsage, setLiveUsage] = useState<GlassLiveUsage | null>(null);
  const [liveActive, setLiveActive] = useState(false);
  const [testingKey, setTestingKey] = useState(false);
  const [testResult, setTestResult] = useState<{ ok: boolean; text: string } | null>(null);
  const [voiceName, setVoiceName] = useState("Puck");
  const [audioSource, setAudioSource] = useState("auto");
  const [audioOutput, setAudioOutput] = useState("auto");
  const [bargeInMode, setBargeInMode] = useState("half_duplex_gate");
  // 会話の中でネット検索と Obsidian 検索を使うか。
  const [webSearch, setWebSearch] = useState(false);
  const [claudianTools, setClaudianTools] = useState(true);
  const [thinkingLevel, setThinkingLevel] = useState("LOW");
  const [outputGain, setOutputGain] = useState(1.0);
  const [wakeRms, setWakeRms] = useState(500);
  const [systemInstruction, setSystemInstruction] = useState("");
  const [streamingText, setStreamingText] = useState("");
  const [activity, setActivity] = useState<
    "idle" | "listening" | "thinking" | "speaking" | "capturing" | "searching_obsidian" | "searching_web"
  >("idle");
  const [autoScroll, setAutoScroll] = useState<boolean>(() => {
    try {
      const saved = window.localStorage.getItem("mivibe.chat.autoScroll");
      return saved === null ? true : saved === "1";
    } catch {
      return true;
    }
  });
  const logRef = useRef<HTMLDivElement | null>(null);
  const [audioDevices, setAudioDevices] = useState<GlassLiveAudioDevices>({
    ok: false,
    inputs: [],
    outputs: [],
  });
  const wsRef = useRef<WebSocket | null>(null);
  const lastSeenKeyRef = useRef("");
  const captureTimerRef = useRef<number | null>(null);
  const busyRef = useRef(false);
  busyRef.current = busy;
  const pendingSaveRef = useRef<Promise<void>>(Promise.resolve());
  const savedSystemInstructionRef = useRef("");
  const [reconnecting, setReconnecting] = useState(false);

  useEffect(() => {
    try {
      window.localStorage.setItem("mivibe.chat.speak", speak ? "1" : "0");
    } catch {
      // ignore storage errors
    }
  }, [speak]);

  useEffect(() => {
    try {
      window.localStorage.setItem("mivibe.chat.autoScroll", autoScroll ? "1" : "0");
    } catch {
      // ignore storage errors
    }
  }, [autoScroll]);

  useEffect(() => {
    if (!autoScroll) return;
    const el = logRef.current;
    if (el) {
      el.scrollTop = el.scrollHeight;
    }
  }, [autoScroll, messages, streamingText]);

  const clearCaptureTimer = useCallback(() => {
    if (captureTimerRef.current !== null) {
      window.clearTimeout(captureTimerRef.current);
      captureTimerRef.current = null;
    }
  }, []);

  const reloadHistory = useCallback(() => {
    void api
      .glassChatHistory()
      .then((answer) => {
        const kept = answer.messages ?? [];
        setMessages(
          kept.map((entry) => ({
            role: entry.role,
            text: String(entry.text ?? ""),
            image: entry.image,
            mode: entry.mode,
            trigger: entry.trigger,
          })),
        );
      })
      .catch(() => {
        // 履歴が読めなくても、会話はできる。
      });
  }, []);

  // 過去の会話はサーバーに置いてある。画面を開いたら読み込む。
  useEffect(() => {
    let alive = true;
    void api
      .glassChatHistory()
      .then((answer) => {
        if (!alive) return;
        const kept = answer.messages ?? [];
        if (kept.length > 0) {
          setMessages(
            kept.map((entry) => ({
              role: entry.role,
              text: String(entry.text ?? ""),
              image: entry.image,
              mode: entry.mode,
              trigger: entry.trigger,
            })),
          );
        }
      })
      .catch(() => {
        // 履歴が読めなくても、会話はできる。
      });
    void api
      .glassLiveStatus?.()
      .then((st) => {
        if (!alive || !st) return;
        setLiveStatus(st);
        const isUp =
          st.status === "live" ||
          st.status === "connecting" ||
          st.status === "reconnecting";
        setLiveActive(isUp);
        if (st.status === "live") {
          setActivity((cur) => (cur === "idle" ? "listening" : cur));
        }
      })
      .catch(() => undefined);
    void api
      .glassLiveUsage?.()
      .then((us) => {
        if (alive && us) setLiveUsage(us);
      })
      .catch(() => undefined);
    void api
      .glassConfig?.()
      .then((cfg) => {
        if (!alive || !cfg?.config) return;
        const live = (cfg.config as Record<string, unknown>).live as
          | Record<string, unknown>
          | undefined;
        if (live?.voice_name) setVoiceName(String(live.voice_name));
        if (live?.audio_source) setAudioSource(String(live.audio_source));
        if (live?.audio_output) setAudioOutput(String(live.audio_output));
        if (live?.barge_in_mode) setBargeInMode(String(live.barge_in_mode));
        if (live?.thinking_level) setThinkingLevel(String(live.thinking_level));
        if (typeof live?.output_gain === "number") setOutputGain(live.output_gain);
        if (typeof live?.wake_rms_threshold === "number") setWakeRms(live.wake_rms_threshold);
        if (typeof live?.system_instruction === "string") {
          setSystemInstruction(live.system_instruction);
          savedSystemInstructionRef.current = live.system_instruction;
        }
        if (typeof live?.enable_web_search === "boolean") {
          setWebSearch(live.enable_web_search);
        }
        if (typeof live?.enable_claudian_tools === "boolean") {
          setClaudianTools(live.enable_claudian_tools);
        }
        if (live?.vision_capture_mode === "wifi_hd" || live?.vision_capture_mode === "wifi") {
          setVisionMode("wifi");
        } else if (live?.vision_capture_mode === "ble") {
          setVisionMode("ble");
        } else if (live?.vision_capture_mode === "auto") {
          setVisionMode("auto");
        }
      })
      .catch(() => undefined);
    void api
      .glassLiveAudioDevices?.()
      .then((devs) => {
        if (alive && devs) setAudioDevices(devs);
      })
      .catch(() => undefined);
    // Keep Live status synced so hands-free "Hiミュウミュウ" wakeup reflects immediately.
    // Instant updates from SSE "mivibe:live" event + gentle 15s fallback poll.
    const applyLiveStatus = (st: GlassLiveStatus | null | undefined) => {
      if (!alive || !st) return;
      setLiveStatus(st);
      const isUp =
        st.status === "live" ||
        st.status === "connecting" ||
        st.status === "reconnecting";
      setLiveActive(isUp);
      if (isUp) {
        if (st.status === "live") {
          setActivity((cur) => (cur === "idle" ? "listening" : cur));
        }
      } else {
        clearCaptureTimer();
        setActivity("idle");
        setStreamingText("");
      }
    };
    const onLiveEvent = (ev: Event) => {
      const detail = (ev as CustomEvent<GlassLiveStatus>).detail;
      applyLiveStatus(detail);
    };
    window.addEventListener("mivibe:live", onLiveEvent);
    const statusTimer = window.setInterval(() => {
      void api
        .glassLiveStatus?.()
        .then(applyLiveStatus)
        .catch(() => undefined);
    }, 15_000);
    // Sync server-recorded Live/wakeword/vision conversations even when
    // the Live call was started outside this tab (auto-connect / Hiミュウミュウ / remote).
    const historyTimer = window.setInterval(() => {
      if (alive && !busyRef.current && document.visibilityState !== "hidden") {
        reloadHistory();
      }
    }, 4_000);
    return () => {
      alive = false;
      window.removeEventListener("mivibe:live", onLiveEvent);
      window.clearInterval(statusTimer);
      window.clearInterval(historyTimer);
      clearCaptureTimer();
      wsRef.current?.close();
      wsRef.current = null;
    };
  }, [clearCaptureTimer, reloadHistory]);

  // 履歴を消す。
  const clearTheHistory = useCallback(async () => {
    try {
      await api.clearGlassChatHistory();
      setMessages([]);
      lastSeenKeyRef.current = "";
      notify(t("chat.historyCleared"), "ok");
    } catch (error) {
      notify(errorWords(t, error), "error");
    }
  }, [notify, t]);

  // Take a picture of the glasses (auto/BLE fast or Wi-Fi high-res).
  // During an active Live call, send snap_ask over WS so Gemini Live sees and explains it live.
  const takeThePicture = useCallback(async () => {
    const modeForTry: "ble" | "wifi" = visionMode === "wifi" ? "wifi" : "ble";
    const liveWs = wsRef.current;
    if (liveActive && liveWs && liveWs.readyState === WebSocket.OPEN) {
      liveWs.send(
        JSON.stringify({
          type: "snap_ask",
          capture_mode: modeForTry === "wifi" ? "wifi_hd" : "ble",
        })
      );
      notify(
        modeForTry === "wifi"
          ? "Live 通話へ Wi-Fi 高解像度撮影をリクエストしました…"
          : "Live 通話へ BLE 撮影をリクエストしました…",
        "ok"
      );
      return;
    }
    setBusy(true);
    try {
      const answer = await api.tryGlass(modeForTry);
      const name = String(answer.name ?? "");
      if (!answer.ok || !name) {
        const reason = String(answer.error || t("chat.noPicture"));
        notify(reason, "error");
        setMessages((current) => [
          ...current,
          { role: "assistant", text: `カメラ撮影に失敗しました: ${reason}`, mode: "vision" },
        ]);
        return;
      }
      setImage(name);
      const photoEntry: TalkEntry = {
        role: "user",
        text: "",
        image: name,
        mode: "vision",
        trigger: "manual",
      };
      setMessages((current) => [...current, photoEntry]);
      void api.glassChatAppend?.(photoEntry).catch(() => undefined);
      notify(`${t("chat.pictureReady")}: ${name}`, "ok");
    } catch (error) {
      const reason = errorWords(t, error);
      notify(reason, "error");
      setMessages((current) => [
        ...current,
        { role: "assistant", text: `カメラ撮影に失敗しました: ${reason}`, mode: "vision" },
      ]);
    } finally {
      setBusy(false);
    }
  }, [liveActive, notify, t, visionMode]);

  // Take the voice of the glasses over BLE, and talk about it.
  const hearTheGlasses = useCallback(async () => {
    setBusy(true);
    setListening(true);
    try {
      const answer = await api.glassVoice(6, true, speak);
      const heard = String(answer.text ?? "");
      if (!heard) {
        notify(theReason(t, answer.error), "error");
        return;
      }
      setMessages((current) => [
        ...current,
        { role: "user", text: heard, mode: "voice" },
      ]);
      const said = String(answer.answer ?? "");
      if (said) {
        setMessages((current) => [
          ...current,
          { role: "assistant", text: said, mode: "voice" },
        ]);
      }
    } catch (error) {
      notify(errorWords(t, error), "error");
    } finally {
      setBusy(false);
      setListening(false);
    }
  }, [notify, speak, t]);

  // Toggle local Hi, MiuMiu wakeup standby (zero API cost while waiting).
  const toggleWakeup = useCallback(async () => {
    if (!api.glassLiveWakeup) return;
    const next = !(liveStatus?.wakeup_enabled ?? false);
    try {
      const updated = await api.glassLiveWakeup(next);
      setLiveStatus(updated);
    } catch (error) {
      notify(errorWords(t, error), "error");
    }
  }, [liveStatus?.wakeup_enabled, notify, t]);

  // Verify the configured Gemini API key via a minimal WebSocket setup probe.
  const testLiveKey = useCallback(async () => {
    if (!api.glassLiveTest) return;
    setTestingKey(true);
    setTestResult(null);
    try {
      const res = await api.glassLiveTest();
      if (res.ok) {
        const msg = `${t("chat.liveTestOk")} (${res.model || "gemini-live-1"} · ${res.latency_ms}ms)`;
        setTestResult({ ok: true, text: msg });
        notify(msg, "ok");
      } else {
        const msg = `${t("chat.liveTestFail")}: ${res.error || res.code || "unknown"}`;
        setTestResult({ ok: false, text: msg });
        notify(msg, "error");
      }
    } catch (error) {
      const msg = `${t("chat.liveTestFail")}: ${errorWords(t, error)}`;
      setTestResult({ ok: false, text: msg });
      notify(msg, "error");
    } finally {
      setTestingKey(false);
    }
  }, [notify, t]);

  // Start or stop Gemini Live real-time session via local loopback sidecar WS.
  const toggleLive = useCallback(() => {
    if (liveActive) {
      clearCaptureTimer();
      const ws = wsRef.current;
      if (ws) {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: "stop" }));
        }
        ws.close();
        wsRef.current = null;
      } else {
        void api.glassLiveStop?.().catch(() => undefined);
      }
      setLiveActive(false);
      setActivity("idle");
      setStreamingText("");
      return;
    }
    if (
      wsRef.current &&
      (wsRef.current.readyState === WebSocket.CONNECTING ||
        wsRef.current.readyState === WebSocket.OPEN)
    ) {
      return;
    }
    if (liveUsage?.blocked) {
      notify(t("chat.budgetBlocked"), "error");
      return;
    }
    const url = liveStatus?.ws_url || "ws://127.0.0.1:8766/live";
    if (!liveStatus?.ws_running) {
      notify(t("chat.liveOffline"), "error");
      return;
    }
    try {
      const ws = new WebSocket(url);
      wsRef.current = ws;
      ws.onopen = () => {
        if (wsRef.current !== ws) return;
        setLiveActive(true);
        ws.send(JSON.stringify({ type: "start", trigger: "manual" }));
      };
      ws.onmessage = (ev) => {
        if (wsRef.current !== ws) return;
        try {
          const data = JSON.parse(String(ev.data)) as Record<string, unknown>;
          if (data.type === "usage") {
            setLiveUsage({
              ok: true,
              session_usd: Number(data.session_usd ?? 0),
              daily_usd: Number(data.daily_usd ?? 0),
              daily_budget_usd: Number(data.daily_budget_usd ?? 0.5),
              blocked: Boolean(data.blocked),
              turns: Number(data.turns ?? 0),
              images: Number(data.images ?? 0),
            });
          } else if (data.type === "activity") {
            const st = String(data.state ?? "idle");
            if (
              st === "idle" ||
              st === "listening" ||
              st === "thinking" ||
              st === "speaking" ||
              st === "capturing"
            ) {
              if (st !== "capturing") clearCaptureTimer();
              setActivity(st);
            }
          } else if (data.type === "transcript") {
            const chunk = String(data.text ?? "");
            if (!data.final) {
              if (data.role !== "user" && chunk) {
                setStreamingText((prev) => prev + chunk);
                setActivity("speaking");
              }
            } else {
              setStreamingText("");
              const dedupeKey = `${data.role}|${chunk}|${data.image ?? ""}`;
              if (dedupeKey !== lastSeenKeyRef.current) {
                lastSeenKeyRef.current = dedupeKey;
                const entry: TalkEntry = {
                  role: data.role === "user" ? "user" : "assistant",
                  text: chunk,
                  image: data.image ? String(data.image) : undefined,
                  mode: (data.mode as TalkEntry["mode"]) || "live",
                  trigger: (data.trigger as TalkEntry["trigger"]) || "manual",
                  model: data.model ? String(data.model) : undefined,
                };
                setMessages((cur) => [...cur, entry]);
              }
              setActivity("listening");
            }
          } else if (data.type === "tool") {
            const cap = data.capture_name ? String(data.capture_name) : "";
            const toolStatus = String(data.status ?? "");
            const toolName = String(data.name ?? "");
            const toolQuery = data.query ? String(data.query) : "";
            const isPhoto =
              toolName === "capture_ble_photo" ||
              toolName === "capture_wifi_photo" ||
              toolName === "vision_image";
            const isObsidian = toolName.startsWith("claudian_");
            const isWebSearch = toolName === "web_search";
            if (toolStatus === "running") {
              if (isPhoto) {
                setActivity("capturing");
                clearCaptureTimer();
                const isWifiShot = toolName === "capture_wifi_photo";
                const waitMs = isWifiShot ? 52_000 : 30_000;
                captureTimerRef.current = window.setTimeout(() => {
                  setActivity("listening");
                  notify(
                    isWifiShot
                      ? "Wi-Fi 撮影がタイムアウトしました（52秒）"
                      : "カメラ撮影がタイムアウトしました（30秒）",
                    "error"
                  );
                }, waitMs);
              } else if (isObsidian) {
                setActivity("searching_obsidian");
                notify(
                  toolQuery ? `Obsidian 検索中: ${toolQuery}` : "Obsidian を検索・確認しています…",
                  "ok"
                );
              } else if (isWebSearch) {
                setActivity("searching_web");
                notify(
                  toolQuery ? `Web 検索中: ${toolQuery}` : "Web を検索しています…",
                  "ok"
                );
              }
            } else if (toolStatus === "sent" && cap) {
              clearCaptureTimer();
              const dedupeKey = `vision|${cap}`;
              if (dedupeKey !== lastSeenKeyRef.current) {
                lastSeenKeyRef.current = dedupeKey;
                const entry: TalkEntry = {
                  role: "user",
                  text: "",
                  image: cap,
                  mode: "vision",
                  trigger: "manual",
                };
                setMessages((cur) => [...cur, entry]);
              }
              setActivity("thinking");
            } else if (toolStatus === "error" || toolStatus === "timeout" || toolStatus === "failed") {
              clearCaptureTimer();
              const errMsg = String(data.error || data.error_code || "処理に失敗しました");
              if (isObsidian) {
                notify(`Obsidian 連携エラー: ${errMsg}`, "error");
              } else if (isWebSearch) {
                notify(`Web 検索エラー: ${errMsg}`, "error");
              } else {
                notify(`カメラ撮影エラー: ${errMsg}`, "error");
                setMessages((cur) => [
                  ...cur,
                  {
                    role: "assistant",
                    text: `カメラ撮影に失敗しました: ${errMsg}（メガネ接続を確認して再試行できます）`,
                    mode: "vision",
                  },
                ]);
              }
              setActivity("listening");
            } else if (toolStatus === "done" || toolStatus === "sent") {
              clearCaptureTimer();
              if (toolName === "capture_wifi_photo" && data.fallback_used) {
                notify("Wi-Fi 撮影に失敗したため BLE 高速画像で代用しました", "ok");
              }
              if (isWebSearch) {
                notify(
                  toolQuery ? `Web 検索結果を取得: ${toolQuery}` : "Web 検索結果を参照しました",
                  "ok"
                );
              }
              if (!isPhoto) setActivity("listening");
            }
          } else if (data.type === "state") {
            const st = String(data.status ?? "");
            if (st === "idle" || st === "wakeup") {
              clearCaptureTimer();
              setLiveActive(false);
              setActivity("idle");
              setStreamingText("");
            } else if (st === "live" || st === "connecting" || st === "reconnecting") {
              setLiveActive(true);
              if (st === "live") setActivity("listening");
            }
          } else if (data.type === "error") {
            const code = String(data.code ?? "");
            const msg = String(data.message ?? code ?? "Live error");
            notify(code === "budget_exceeded" ? t("chat.budgetBlocked") : msg, "error");
            if (
              code === "budget_exceeded" ||
              code === "no_api_key" ||
              code === "ws_error" ||
              code === "setup_incomplete" ||
              code === "server_error" ||
              code === "idle_timeout" ||
              code === "max_session"
            ) {
              clearCaptureTimer();
              setLiveActive(false);
              setActivity("idle");
              setStreamingText("");
            }
          }
        } catch {
          // Ignore malformed frame.
        }
      };
      ws.onclose = () => {
        if (wsRef.current !== ws) return;
        clearCaptureTimer();
        setLiveActive(false);
        setActivity("idle");
        setStreamingText("");
        wsRef.current = null;
      };
      ws.onerror = () => {
        if (wsRef.current !== ws) return;
        clearCaptureTimer();
        notify(t("chat.liveOffline"), "error");
        setLiveActive(false);
        setActivity("idle");
        setStreamingText("");
      };
    } catch {
      notify(t("chat.liveOffline"), "error");
    }
  }, [clearCaptureTimer, liveActive, liveStatus?.ws_running, liveStatus?.ws_url, liveUsage?.blocked, notify, t]);

  // Send the message, with the picture if there is one.
  const send = useCallback(async () => {
    const message = text.trim();
    if (!message && !image) {
      notify(t("chat.nothingToSay"), "error");
      return;
    }
    // When a Live session is active and no image is attached, route typed text
    // directly into the open Gemini Live session for instant audio+text reply.
    if (
      liveActive &&
      !image &&
      wsRef.current &&
      wsRef.current.readyState === WebSocket.OPEN
    ) {
      wsRef.current.send(JSON.stringify({ type: "text", text: message }));
      setText("");
      return;
    }
    const mode: TalkEntry["mode"] = image ? "vision" : "text";
    const said: TalkMessage = { role: "user", text: message, image, mode };
    if (image) {
      // Keep the latest image attachment cleared cleanly; user preview already shown.
      if (message) setMessages((current) => [...current, { ...said, image: "" }]);
    } else {
      setMessages((current) => [...current, said]);
    }
    setText("");
    setImage("");
    setBusy(true);
    try {
      const answer = await api.glassChat(message, said.image ?? "", speak);
      setMessages((current) => [
        ...current,
        { role: "assistant", text: String(answer.answer ?? ""), mode },
      ]);
    } catch (error) {
      notify(errorWords(t, error), "error");
    } finally {
      setBusy(false);
    }
  }, [image, liveActive, notify, speak, t, text]);

  const saveLiveOption = useCallback(
    (patch: {
      voice_name?: string;
      audio_source?: string;
      audio_output?: string;
      barge_in_mode?: string;
      thinking_level?: string;
      output_gain?: number;
      wake_rms_threshold?: number;
      system_instruction?: string;
      vision_capture_mode?: string;
      enable_web_search?: boolean;
      enable_claudian_tools?: boolean;
    }) => {
      const prev = {
        voiceName,
        audioSource,
        audioOutput,
        bargeInMode,
        thinkingLevel,
        outputGain,
        wakeRms,
        systemInstruction,
        visionMode,
        webSearch,
        claudianTools,
      };
      if (patch.voice_name !== undefined) setVoiceName(patch.voice_name);
      if (patch.audio_source !== undefined) setAudioSource(patch.audio_source);
      if (patch.audio_output !== undefined) setAudioOutput(patch.audio_output);
      if (patch.barge_in_mode !== undefined) setBargeInMode(patch.barge_in_mode);
      if (patch.thinking_level !== undefined) setThinkingLevel(patch.thinking_level);
      if (patch.output_gain !== undefined) setOutputGain(patch.output_gain);
      if (patch.wake_rms_threshold !== undefined) setWakeRms(patch.wake_rms_threshold);
      if (patch.system_instruction !== undefined) setSystemInstruction(patch.system_instruction);
      if (patch.enable_web_search !== undefined) setWebSearch(patch.enable_web_search);
      if (patch.enable_claudian_tools !== undefined) setClaudianTools(patch.enable_claudian_tools);
      if (patch.vision_capture_mode !== undefined) {
        setVisionMode(
          patch.vision_capture_mode === "wifi_hd"
            ? "wifi"
            : patch.vision_capture_mode === "auto"
              ? "auto"
              : "ble"
        );
      }
      const run = pendingSaveRef.current.then(async () => {
        try {
          await api.saveGlassConfig?.({ live: patch });
          if (patch.system_instruction !== undefined) {
            savedSystemInstructionRef.current = patch.system_instruction;
          }
          notify(
            patch.vision_capture_mode !== undefined && liveActive
              ? "撮影モードを保存しました（通話中への反映は「再接続」を押してください）"
              : t("glass.saved"),
            "ok"
          );
          const st = await api.glassLiveStatus?.();
          if (st) setLiveStatus(st);
        } catch (error) {
          if (patch.voice_name !== undefined) setVoiceName(prev.voiceName);
          if (patch.audio_source !== undefined) setAudioSource(prev.audioSource);
          if (patch.audio_output !== undefined) setAudioOutput(prev.audioOutput);
          if (patch.barge_in_mode !== undefined) setBargeInMode(prev.bargeInMode);
          if (patch.thinking_level !== undefined) setThinkingLevel(prev.thinkingLevel);
          if (patch.output_gain !== undefined) setOutputGain(prev.outputGain);
          if (patch.wake_rms_threshold !== undefined) setWakeRms(prev.wakeRms);
          if (patch.system_instruction !== undefined) setSystemInstruction(prev.systemInstruction);
          if (patch.vision_capture_mode !== undefined) setVisionMode(prev.visionMode);
          if (patch.enable_web_search !== undefined) setWebSearch(prev.webSearch);
          if (patch.enable_claudian_tools !== undefined) setClaudianTools(prev.claudianTools);
          notify(errorWords(t, error), "error");
        }
      });
      pendingSaveRef.current = run;
      return run;
    },
    [audioOutput, audioSource, bargeInMode, claudianTools, liveActive, notify, outputGain, systemInstruction, t, thinkingLevel, visionMode, voiceName, wakeRms, webSearch]
  );

  const reconnectWithSettings = useCallback(async () => {
    if (reconnecting) return;
    setReconnecting(true);
    try {
      if (systemInstruction !== savedSystemInstructionRef.current) {
        await saveLiveOption({ system_instruction: systemInstruction });
      }
      await pendingSaveRef.current;
      const res = await api.glassLiveReconnect?.();
      if (res?.ok) {
        notify(res.resumed ? "会話の続きで再接続中…" : "新設定で再接続中…", "ok");
      } else {
        notify(res?.error || t("chat.liveOffline"), "error");
      }
    } catch (error) {
      notify(errorWords(t, error), "error");
    } finally {
      setReconnecting(false);
    }
  }, [notify, reconnecting, saveLiveOption, systemInstruction, t]);

  const personaPresets = [
    { label: "標準（指定なし）", text: "" },
    { label: "日本語で簡潔", text: "常に日本語で、短く簡潔に分かりやすく答えてください。" },
    { label: "MiuMiu（シーズ犬）", text: "あなたはユーモアたっぷりのシーズ犬AIアシスタント『MiuMiu』です。常に日本語で明るく簡潔に答えてください。" },
    { label: "ビジネス丁寧", text: "常に丁寧な敬語の日本語で、要点を簡潔に答えてください。" },
  ];

  const renderVoiceWave = (variant: "listening" | "speaking" | "subtle" = "listening") => (
    <span className={`voice-wave voice-wave--${variant}`} aria-hidden="true">
      <span className="voice-wave__bar" />
      <span className="voice-wave__bar" />
      <span className="voice-wave__bar" />
      <span className="voice-wave__bar" />
      <span className="voice-wave__bar" />
    </span>
  );

  const activityLabel =
    activity === "capturing" ? (
      <span className="inline-icon-text"><IconCamera size={13} /> 撮影中…</span>
    ) : activity === "searching_obsidian" ? (
      <span className="inline-icon-text"><IconBook size={13} /> Obsidian 検索中…</span>
    ) : activity === "searching_web" ? (
      <span className="inline-icon-text"><IconGlobe size={13} /> Web 検索中…</span>
    ) : activity === "speaking" ? (
      <span className="inline-icon-text">{renderVoiceWave("speaking")} <IconVolume size={13} /> 話中</span>
    ) : activity === "thinking" ? (
      <span className="inline-icon-text"><IconSpark size={13} /> 思考中</span>
    ) : activity === "listening" ? (
      <span className="inline-icon-text">{renderVoiceWave("listening")} <IconMic size={13} /> 聞き取り中</span>
    ) : null;

  const activityModifier =
    activity === "listening"
      ? " talk__activity--listening"
      : activity === "speaking"
        ? " talk__activity--speaking"
        : activity === "capturing"
          ? " talk__activity--capturing"
          : "";

  const isReceivingVoice = listening || activity === "listening";

  const voicePresets = [
    { value: "Puck", ja: "Puck（男性・明るい／70+言語・日本語）", zh: "Puck（男声・明快／70+语言）", en: "Puck (Male · Upbeat · 70+ langs)" },
    { value: "Charon", ja: "Charon（男性・低音／70+言語・日本語）", zh: "Charon（男声・低音／70+语言）", en: "Charon (Male · Deep · 70+ langs)" },
    { value: "Fenrir", ja: "Fenrir（男性・爽やか／70+言語・日本語）", zh: "Fenrir（男声・清爽／70+语言）", en: "Fenrir (Male · Energetic · 70+ langs)" },
    { value: "Orus", ja: "Orus（男性・力強い／70+言語・日本語）", zh: "Orus（男声・有力／70+语言）", en: "Orus (Male · Firm · 70+ langs)" },
    { value: "Kore", ja: "Kore（女性・丁寧／70+言語・日本語）", zh: "Kore（女声・清晰／70+语言）", en: "Kore (Female · Clear · 70+ langs)" },
    { value: "Aoede", ja: "Aoede（女性・軽快／70+言語・日本語）", zh: "Aoede（女声・轻快／70+语言）", en: "Aoede (Female · Breezy · 70+ langs)" },
    { value: "Leda", ja: "Leda（女性・柔らかい／70+言語・日本語）", zh: "Leda（女声・柔和／70+语言）", en: "Leda (Female · Soft · 70+ langs)" },
    { value: "Zephyr", ja: "Zephyr（女性・知的／70+言語・日本語）", zh: "Zephyr（女声・知性／70+语言）", en: "Zephyr (Female · Bright · 70+ langs)" },
  ];

  const hs600In = audioDevices.inputs.find((d) => d.is_glasses)?.name ?? "";
  const pcIn = audioDevices.inputs.find((d) => !d.is_glasses)?.name ?? "";
  const hs600Out = audioDevices.outputs.find((d) => d.is_glasses)?.name ?? "";
  const pcOut = audioDevices.outputs.find((d) => !d.is_glasses)?.name ?? "";

  const badgeLabel = (mode?: TalkEntry["mode"], trigger?: TalkEntry["trigger"]) => {
    if (trigger === "wakeword") return t("chat.modeWake");
    if (mode === "vision") return t("chat.modeVision");
    if (mode === "live") return t("chat.modeLive");
    if (mode === "voice") return "VOICE";
    return t("chat.modeText");
  };

  return (
    <div>
      <Card title={t("chat.title")} hint={t("chat.hint")}>
        <div className="talk">
          {liveStatus || liveUsage ? (
            <div className="talk__tools" data-testid="live-status-bar">
              {liveStatus?.remote_voice_active ? (
                <span className="talk__voice" role="status" data-testid="remote-voice-badge">
                  {t("chat.remoteVoiceActive")}
                </span>
              ) : null}
              {liveStatus?.mic_fallback ? (
                <span className="talk__voice" role="alert">
                  {t("chat.micFallback")}
                </span>
              ) : null}
              {liveUsage?.blocked ? (
                <span className="talk__voice" role="alert">
                  {t("chat.budgetBlocked")}
                </span>
              ) : null}
              {activityLabel ? (
                <span className={`talk__activity${activityModifier}`} data-testid="live-activity">
                  {activityLabel}
                </span>
              ) : liveStatus?.wakeup_enabled && !liveActive ? (
                <span className="talk__activity talk__activity--wakeup" data-testid="live-wakeup-wave">
                  <span className="talk__wave-dot" aria-hidden="true" />
                  {renderVoiceWave("subtle")}
                  <span>Hi, MiuMiu 待機中</span>
                </span>
              ) : null}
              {liveStatus?.last_error ? (
                <span className="logline logline--error" role="alert">
                  [{liveStatus.last_error.at}] {liveStatus.last_error.message}
                </span>
              ) : null}
              {liveUsage ? (
                <span className="talk__voice">
                  {t("chat.costLabel")}: ${liveUsage.daily_usd.toFixed(2)} / $
                  {liveUsage.daily_budget_usd.toFixed(2)}
                </span>
              ) : null}
            </div>
          ) : null}

          <div className="talk__tools" data-testid="live-search-bar">
            <label className="talk__voice">
              <input
                type="checkbox"
                aria-label="live-web-search"
                checked={webSearch}
                onChange={(e) =>
                  void saveLiveOption({ enable_web_search: e.target.checked })
                }
              />{" "}
              {language === "ja" ? "ネット検索" : language === "zh" ? "联网搜索" : "Web search"}
            </label>
            <label className="talk__voice">
              <input
                type="checkbox"
                aria-label="live-claudian-tools"
                checked={claudianTools}
                onChange={(e) =>
                  void saveLiveOption({ enable_claudian_tools: e.target.checked })
                }
              />{" "}
              {language === "ja" ? "Obsidian 検索" : language === "zh" ? "Obsidian 搜索" : "Obsidian search"}
            </label>
            <label className="talk__voice" style={{ cursor: "pointer" }}>
              <input
                type="checkbox"
                aria-label="chat-auto-scroll"
                checked={autoScroll}
                onChange={(e) => setAutoScroll(e.target.checked)}
                style={{ verticalAlign: "middle", marginRight: 4 }}
              />
              {language === "ja" ? "自動スクロール" : language === "zh" ? "自动滚动" : "Auto-scroll"}
            </label>
          </div>

          <details className="live-drawer" data-testid="live-settings-drawer">
            <summary className="live-drawer__summary">
              <span>
                {language === "ja"
                  ? "Live 詳細設定（声・入出力・割込・速度・キャラ）"
                  : language === "zh"
                    ? "Live 详细设置（声音・输入输出・打断・速度・角色）"
                    : "Live settings (voice, audio I/O, barge-in, speed, persona)"}
              </span>
              <span className="num">
                {voiceName} · {thinkingLevel} · {outputGain.toFixed(1)}x
              </span>
            </summary>
            <div className="live-drawer__body">
          <div className="talk__tools" data-testid="live-audio-bar">
            <label className="talk__voice">
              {t("chat.voicePreset")}:{" "}
              <select
                aria-label="live-voice-preset"
                value={voiceName}
                onChange={(e) => void saveLiveOption({ voice_name: e.target.value })}
              >
                {voicePresets.map((v) => (
                  <option key={v.value} value={v.value}>
                    {language === "ja" ? v.ja : language === "zh" ? v.zh : v.en}
                  </option>
                ))}
              </select>
            </label>
            {liveActive ? (
              <button
                type="button"
                className="actions__button"
                disabled={reconnecting}
                onClick={() => void reconnectWithSettings()}
              >
                {reconnecting ? "再接続中…" : "この声で再接続"}
              </button>
            ) : null}
            <label className="talk__voice">
              {t("chat.audioInput")}:{" "}
              <select
                aria-label="live-audio-input"
                value={audioSource}
                onChange={(e) => void saveLiveOption({ audio_source: e.target.value })}
              >
                <option value="auto">
                  {language === "ja" ? "自動" : language === "zh" ? "自动" : "Auto"}
                  {hs600In ? `（${hs600In}）` : ""}
                </option>
                <option value="glasses_hfp">
                  {hs600In ? `HS600: ${hs600In}` : "HS600 HFP 16kHz"}
                </option>
                <option value="pc_mic">
                  {pcIn ? `PC: ${pcIn}` : "PC Mic"}
                </option>
                <option value="glasses_ble">HS600 BLE Opus</option>
              </select>
            </label>
            <label className="talk__voice">
              {t("chat.audioOutput")}:{" "}
              <select
                aria-label="live-audio-output"
                value={audioOutput}
                onChange={(e) => void saveLiveOption({ audio_output: e.target.value })}
              >
                <option value="auto">
                  {language === "ja" ? "自動" : language === "zh" ? "自动" : "Auto"}
                  {hs600Out ? `（${hs600Out}）` : ""}
                </option>
                <option value="glasses_hfp">
                  {hs600Out ? `HS600: ${hs600Out}` : "HS600 Speaker"}
                </option>
                <option value="pc_speaker">
                  {pcOut ? `PC: ${pcOut}` : "PC Speaker"}
                </option>
              </select>
            </label>
          </div>

          <div className="talk__tools" data-testid="live-tuning-bar">
            <label className="talk__voice">
              割込:{" "}
              <select
                aria-label="live-barge-in"
                value={bargeInMode}
                onChange={(e) => void saveLiveOption({ barge_in_mode: e.target.value })}
              >
                <option value="half_duplex_gate">半二重（エコー防止）</option>
                <option value="auto_vad">割り込み OK（自動 VAD）</option>
                <option value="ptt">PTT（押しながら）</option>
              </select>
            </label>
            <label className="talk__voice">
              応答速度:{" "}
              <select
                aria-label="live-thinking-level"
                value={thinkingLevel}
                onChange={(e) => void saveLiveOption({ thinking_level: e.target.value })}
              >
                <option value="MINIMAL">高速（MINIMAL）</option>
                <option value="LOW">標準（LOW）</option>
                <option value="MEDIUM">熟考（MEDIUM）</option>
              </select>
            </label>
            <label className="talk__voice">
              音量 {outputGain.toFixed(1)}x{" "}
              <input
                type="range"
                min={0.2}
                max={2.0}
                step={0.1}
                value={outputGain}
                aria-label="live-output-gain"
                onChange={(e) => setOutputGain(Number(e.target.value))}
                onPointerUp={(e) => void saveLiveOption({ output_gain: Number(e.currentTarget.value) })}
                onKeyUp={(e) => void saveLiveOption({ output_gain: Number(e.currentTarget.value) })}
                onTouchEnd={(e) => void saveLiveOption({ output_gain: Number(e.currentTarget.value) })}
                style={{ width: 80, verticalAlign: "middle" }}
              />
            </label>
            <label className="talk__voice">
              ウェイク感度 {wakeRms}{" "}
              <input
                type="range"
                min={100}
                max={3000}
                step={50}
                value={wakeRms}
                aria-label="live-wake-rms"
                onChange={(e) => setWakeRms(Number(e.target.value))}
                onPointerUp={(e) => void saveLiveOption({ wake_rms_threshold: Number(e.currentTarget.value) })}
                onKeyUp={(e) => void saveLiveOption({ wake_rms_threshold: Number(e.currentTarget.value) })}
                onTouchEnd={(e) => void saveLiveOption({ wake_rms_threshold: Number(e.currentTarget.value) })}
                style={{ width: 80, verticalAlign: "middle" }}
              />
            </label>
          </div>

          <div className="talk__tools" data-testid="live-persona-bar">
            <label className="talk__voice">
              キャラ:{" "}
              <select
                aria-label="live-persona-preset"
                value={
                  personaPresets.some((p) => p.text === systemInstruction)
                    ? systemInstruction
                    : "__custom__"
                }
                onChange={(e) => {
                  if (e.target.value !== "__custom__") {
                    void saveLiveOption({ system_instruction: e.target.value });
                  }
                }}
              >
                {personaPresets.map((p) => (
                  <option key={p.label} value={p.text}>
                    {p.label}
                  </option>
                ))}
                <option value="__custom__">カスタム</option>
              </select>
            </label>
            <input
              type="text"
              className="talk__box"
              style={{ minWidth: 180, padding: "4px 8px", fontSize: 12 }}
              value={systemInstruction}
              placeholder="システム指示（例: 常に日本語で簡潔に答えてください）"
              onChange={(e) => setSystemInstruction(e.target.value)}
              onBlur={() => {
                if (systemInstruction !== savedSystemInstructionRef.current) {
                  void saveLiveOption({ system_instruction: systemInstruction });
                }
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  if (systemInstruction !== savedSystemInstructionRef.current) {
                    void saveLiveOption({ system_instruction: systemInstruction });
                  }
                }
              }}
            />
            {systemInstruction !== savedSystemInstructionRef.current ? (
              <button
                type="button"
                className="btn btn--primary btn--small"
                onClick={() =>
                  void saveLiveOption({ system_instruction: systemInstruction })
                }
              >
                未保存 · {t("buttons.save")}
              </button>
            ) : null}
          </div>
            </div>
          </details>

          <div className="talk__log" ref={logRef}>
            {messages.length === 0 && !streamingText ? (
              <p className="talk__empty">{t("chat.empty")}</p>
            ) : (
              messages.map((message, index) => (
                <div
                  className={`talk__message talk__message--${message.role}`}
                  key={`${message.role}-${index}`}
                >
                  <div className="talk__who">
                    {message.role === "user" ? t("chat.you") : t("chat.agent")}{" "}
                    <span className="talk__badge" data-mode={message.mode ?? "text"}>
                      {badgeLabel(message.mode, message.trigger)}
                    </span>
                  </div>
                  {message.image ? (
                    <a
                      href={`/api/glass/captures/${encodeURIComponent(message.image)}?full=1`}
                      target="_blank"
                      rel="noreferrer"
                      title={message.image}
                    >
                      <img
                        className="talk__image"
                        src={`/api/glass/captures/${encodeURIComponent(message.image)}`}
                        alt={message.image}
                      />
                    </a>
                  ) : null}
                  {message.text ? (
                    <div className="talk__text">{message.text}</div>
                  ) : null}
                </div>
              ))
            )}
            {streamingText ? (
              <div className="talk__message talk__message--assistant talk__streaming" data-testid="live-streaming">
                <div className="talk__who">
                  {t("chat.agent")} <span className="talk__badge" data-mode="live">LIVE</span>
                </div>
                <div className="talk__text">{streamingText}</div>
              </div>
            ) : null}
            {isReceivingVoice ? (
              <div className="talk__live-bar" role="status" data-testid="live-voice-wave">
                {renderVoiceWave("listening")}
                <IconMic size={14} />
                <span>音声を受信中…</span>
              </div>
            ) : activity === "speaking" ? (
              <div className="talk__live-bar talk__live-bar--speaking" role="status" data-testid="live-voice-wave">
                {renderVoiceWave("speaking")}
                <IconVolume size={14} />
                <span>音声で応答中…</span>
              </div>
            ) : null}
          </div>

          <div className="talk__tools">
            <button
              className="actions__button"
              onClick={() => void takeThePicture()}
              disabled={busy}
            >
              {t("chat.takePicture")}
            </button>
            <select
              aria-label="vision-mode"
              value={visionMode}
              onChange={(event) => {
                const raw = event.target.value;
                const next: "auto" | "ble" | "wifi" =
                  raw === "wifi" ? "wifi" : raw === "auto" ? "auto" : "ble";
                setVisionMode(next);
                void saveLiveOption({
                  vision_capture_mode:
                    next === "wifi" ? "wifi_hd" : next === "auto" ? "auto" : "ble",
                });
              }}
              disabled={busy}
            >
              <option value="auto">自動（BLE高速 / OCR時Wi-Fi）</option>
              <option value="ble">{t("chat.visionBle")}</option>
              <option value="wifi">{t("chat.visionWifi")}</option>
            </select>
            <button
              className="actions__button"
              onClick={() => void hearTheGlasses()}
              disabled={busy}
            >
              {t("chat.glassesVoice")}
            </button>
            <button
              className={`actions__button${liveStatus?.wakeup_enabled ? " actions__button--active" : ""}`}
              onClick={() => void toggleWakeup()}
              disabled={busy}
            >
              {liveStatus?.wakeup_enabled ? t("chat.wakeupOn") : t("chat.wakeupOff")}
            </button>
            <button
              className={`actions__button${liveActive ? " actions__button--active" : ""}`}
              onClick={toggleLive}
              disabled={busy}
            >
              {liveActive ? t("chat.liveStop") : t("chat.liveStart")}
            </button>
            <button
              className="actions__button"
              onClick={() => void testLiveKey()}
              disabled={busy || testingKey}
            >
              {testingKey ? t("chat.liveTesting") : t("chat.liveTest")}
            </button>
            {testResult ? (
              <span className="talk__voice" role={testResult.ok ? "status" : "alert"}>
                {testResult.text}
              </span>
            ) : null}
            {messages.length > 0 ? (
              <button
                className="actions__button"
                onClick={() => void clearTheHistory()}
                disabled={busy}
              >
                {t("chat.clearHistory")}
              </button>
            ) : null}
            {listening ? (
              <span className="talk__voice talk__voice--active" role="status" data-testid="listening-wave">
                {renderVoiceWave("listening")}
                <span>{t("chat.listening")}</span>
              </span>
            ) : null}
            <span className="talk__voice">{t("chat.voiceHint")}</span>
            <button
              className={`actions__button${speak ? " actions__button--active" : ""}`}
              onClick={() => setSpeak((value) => !value)}
              disabled={busy}
            >
              {t("chat.speak")}
            </button>
            {image ? (
              <span className="talk__attached">
                {t("chat.attached")}: {image}
              </span>
            ) : null}
          </div>

          <div className="talk__input">
            <input
              className={`talk__box${isReceivingVoice ? " talk__box--listening" : ""}`}
              type="text"
              value={text}
              placeholder={t("chat.placeholder")}
              // The microphone of the remote types its words into the
              // window that has the focus, so the box of the message has
              // to have it.
              autoFocus
              onChange={(event) => setText(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  event.preventDefault();
                  void send();
                }
              }}
            />
            <button
              className="btn btn--primary"
              onClick={() => void send()}
              disabled={busy}
            >
              {t("chat.send")}
            </button>
          </div>
        </div>
      </Card>
    </div>
  );
}
