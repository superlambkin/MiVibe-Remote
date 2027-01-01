import { useCallback, useEffect, useRef, useState } from "react";
import { useI18n } from "../i18n";
import type { MessageKey } from "../i18n/messages";
import { Card } from "../components/Primitives";
import {
  api,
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
  const { t } = useI18n();
  const [messages, setMessages] = useState<TalkMessage[]>([]);
  const [text, setText] = useState("");
  const [image, setImage] = useState("");
  const [visionMode, setVisionMode] = useState<"ble" | "wifi">("ble");
  const [speak, setSpeak] = useState(false);
  const [busy, setBusy] = useState(false);
  const [listening, setListening] = useState(false);
  const [liveStatus, setLiveStatus] = useState<GlassLiveStatus | null>(null);
  const [liveUsage, setLiveUsage] = useState<GlassLiveUsage | null>(null);
  const [liveActive, setLiveActive] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);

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
        if (alive && st) setLiveStatus(st);
      })
      .catch(() => undefined);
    void api
      .glassLiveUsage?.()
      .then((us) => {
        if (alive && us) setLiveUsage(us);
      })
      .catch(() => undefined);
    return () => {
      alive = false;
      wsRef.current?.close();
      wsRef.current = null;
    };
  }, []);

  // 履歴を消す。
  const clearTheHistory = useCallback(async () => {
    try {
      await api.clearGlassChatHistory();
      setMessages([]);
      notify(t("chat.historyCleared"), "ok");
    } catch (error) {
      notify(errorWords(t, error), "error");
    }
  }, [notify, t]);

  // Take a picture of the glasses (BLE fast or Wi-Fi high-res), so it can be put into the talk.
  const takeThePicture = useCallback(async () => {
    setBusy(true);
    try {
      const answer = await api.tryGlass(visionMode);
      const name = String(answer.name ?? "");
      if (!name) {
        notify(t("chat.noPicture"), "error");
        return;
      }
      setImage(name);
      notify(`${t("chat.pictureReady")}: ${name}`, "ok");
    } catch (error) {
      notify(errorWords(t, error), "error");
    } finally {
      setBusy(false);
    }
  }, [notify, t, visionMode]);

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

  // Start or stop Gemini Live real-time session via local loopback sidecar WS.
  const toggleLive = useCallback(() => {
    if (liveActive) {
      wsRef.current?.send(JSON.stringify({ type: "stop" }));
      wsRef.current?.close();
      wsRef.current = null;
      setLiveActive(false);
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
        setLiveActive(true);
        ws.send(JSON.stringify({ type: "start", trigger: "manual" }));
      };
      ws.onmessage = (ev) => {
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
          } else if (data.type === "transcript" && data.final) {
            const entry: TalkEntry = {
              role: data.role === "user" ? "user" : "assistant",
              text: String(data.text ?? ""),
              image: data.image ? String(data.image) : undefined,
              mode: (data.mode as TalkEntry["mode"]) || "live",
              trigger: (data.trigger as TalkEntry["trigger"]) || "manual",
              model: data.model ? String(data.model) : undefined,
            };
            setMessages((cur) => [...cur, entry]);
            void api.glassChatAppend?.(entry).catch(() => undefined);
          } else if (data.type === "error" && data.code === "budget_exceeded") {
            notify(t("chat.budgetBlocked"), "error");
            setLiveActive(false);
          }
        } catch {
          // Ignore malformed frame.
        }
      };
      ws.onclose = () => {
        setLiveActive(false);
        wsRef.current = null;
      };
      ws.onerror = () => {
        notify(t("chat.liveOffline"), "error");
        setLiveActive(false);
      };
    } catch {
      notify(t("chat.liveOffline"), "error");
    }
  }, [liveActive, liveStatus?.ws_running, liveStatus?.ws_url, liveUsage?.blocked, notify, t]);

  // Send the message, with the picture if there is one.
  const send = useCallback(async () => {
    const message = text.trim();
    if (!message && !image) {
      notify(t("chat.nothingToSay"), "error");
      return;
    }
    const mode: TalkEntry["mode"] = image ? "vision" : "text";
    const said: TalkMessage = { role: "user", text: message, image, mode };
    setMessages((current) => [...current, said]);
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
  }, [image, notify, speak, t, text]);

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
              {liveUsage ? (
                <span className="talk__voice">
                  {t("chat.costLabel")}: ${liveUsage.daily_usd.toFixed(2)} / $
                  {liveUsage.daily_budget_usd.toFixed(2)}
                </span>
              ) : null}
            </div>
          ) : null}

          <div className="talk__log">
            {messages.length === 0 ? (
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
                    <img
                      className="talk__image"
                      src={`/api/glass/captures/${message.image}`}
                      alt={message.image}
                    />
                  ) : null}
                  {message.text ? (
                    <div className="talk__text">{message.text}</div>
                  ) : null}
                </div>
              ))
            )}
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
              onChange={(event) =>
                setVisionMode(event.target.value === "wifi" ? "wifi" : "ble")
              }
              disabled={busy}
            >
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
              <span className="talk__voice">{t("chat.listening")}</span>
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
              className="talk__box"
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
