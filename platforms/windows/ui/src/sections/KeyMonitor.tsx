import { useEffect, useState } from "react";
import { api } from "../api/client";
import { useI18n } from "../i18n";
import { Card, Pill } from "../components/Primitives";
import { useAppEvents } from "../components/useAppEvents";

export interface KeyEvent {
  name: string;
  usage: string;
  at: string;
}

/**
 * The key monitor.  It shows what the remote actually sent, so a broken
 * mapping can be told apart from a remote that does not talk to the
 * computer at all.
 */
export function KeyMonitor() {
  const { t } = useI18n();
  const [keys, setKeys] = useState<KeyEvent[]>([]);

  // The stream pushes every key as it arrives, so the list is live.
  useAppEvents(
    (event) => {
      const name = event.name;
      if (!name) return;
      setKeys((current) =>
        [
          {
            name,
            usage: event.usage ?? "",
            at: event.at ?? "",
          },
          ...current,
        ].slice(0, 20)
      );
    },
    () => undefined
  );

  useEffect(() => {
    let alive = true;
    const poll = async () => {
      try {
        const info = await api.lastKeys();
        if (alive) setKeys(info.keys);
      } catch {
        if (alive) setKeys([]);
      }
    };
    void poll();
    const timer = window.setInterval(poll, 700);
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, []);

  return (
    <Card
      title={t("monitor.title")}
      hint={t("monitor.hint")}
      aside={
        <Pill tone={keys.length > 0 ? "ok" : "idle"}>
          {keys.length > 0 ? t("monitor.received") : t("monitor.waiting")}
        </Pill>
      }
    >
      {keys.length > 0 ? (
        <div className="monitor">
          {keys.map((key, index) => (
            <div className="monitor__row" key={`${key.at}-${key.usage}-${index}`}>
              <span className="monitor__name">{key.name}</span>
              <span className="monitor__usage mono">{key.usage}</span>
              <span className="monitor__at mono">{key.at}</span>
            </div>
          ))}
        </div>
      ) : (
        <p className="muted">{t("monitor.empty")}</p>
      )}
    </Card>
  );
}
