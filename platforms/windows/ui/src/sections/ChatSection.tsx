import { useCallback, useEffect, useState } from "react";
import { useI18n } from "../i18n";
import type { MessageKey } from "../i18n/messages";
import { Card } from "../components/Primitives";
import { api } from "../api/client";
import { errorWords } from "../components/errorWords";

interface TalkMessage {
  /** Who said it. */
  role: "user" | "assistant";
  /** The words. */
  text: string;
  /** The picture of the glasses that was put into the talk. */
  image?: string;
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
  const [speak, setSpeak] = useState(false);
  const [busy, setBusy] = useState(false);
  const [listening, setListening] = useState(false);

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
            })),
          );
        }
      })
      .catch(() => {
        // 履歴が読めなくても、会話はできる。
      });
    return () => {
      alive = false;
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

  // Take a picture of the glasses, so it can be put into the talk.
  const takeThePicture = useCallback(async () => {
    setBusy(true);
    try {
      const answer = await api.tryGlass("ble");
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
  }, [notify, t]);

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
        { role: "user", text: heard },
      ]);
      const said = String(answer.answer ?? "");
      if (said) {
        setMessages((current) => [
          ...current,
          { role: "assistant", text: said },
        ]);
      }
    } catch (error) {
      notify(errorWords(t, error), "error");
    } finally {
      setBusy(false);
      setListening(false);
    }
  }, [notify, speak, t]);

  // Send the message, with the picture if there is one.
  const send = useCallback(async () => {
    const message = text.trim();
    if (!message && !image) {
      notify(t("chat.nothingToSay"), "error");
      return;
    }
    const said: TalkMessage = { role: "user", text: message, image };
    setMessages((current) => [...current, said]);
    setText("");
    setImage("");
    setBusy(true);
    try {
      const answer = await api.glassChat(message, said.image ?? "", speak);
      setMessages((current) => [
        ...current,
        { role: "assistant", text: String(answer.answer ?? "") },
      ]);
    } catch (error) {
      notify(errorWords(t, error), "error");
    } finally {
      setBusy(false);
    }
  }, [image, notify, speak, t, text]);

  return (
    <div>
      <Card title={t("chat.title")} hint={t("chat.hint")}>
        <div className="talk">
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
                    {message.role === "user" ? t("chat.you") : t("chat.agent")}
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
            <button
              className="actions__button"
              onClick={() => void hearTheGlasses()}
              disabled={busy}
            >
              {t("chat.glassesVoice")}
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
