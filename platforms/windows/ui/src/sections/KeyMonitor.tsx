import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import { useI18n } from "../i18n";
import { Card, Pill } from "../components/Primitives";
import { RemoteMap } from "../components/RemoteMap";
import { useAppEvents } from "../components/useAppEvents";
import { outputFor } from "../components/actionText";

export interface KeyEvent {
  name: string;
  usage: string;
  at: string;
}

/**
 * The key monitor.  It shows what the remote actually sent, with the pressed
 * key lit up on the drawing, so a broken mapping can be told apart from a
 * remote that does not talk to the computer at all.
 */
export function KeyMonitor() {
  const { t } = useI18n();
  const [keys, setKeys] = useState<KeyEvent[]>([]);
  const [pressed, setPressed] = useState("");
  const [bindings, setBindings] = useState<Record<string, unknown[]>>({});
  const [cycleTarget, setCycleTarget] = useState("");

  // The bindings of the profile in use are read again, so the output of a
  // key is the output of the mapping that is in use now.
  const load = useCallback(async () => {
    try {
      const state = await api.state();
      setBindings((state.bindings?.button_bindings ?? {}) as Record<
        string,
        unknown[]
      >);
      setCycleTarget(state.cycle_target ?? "");
    } catch {
      setBindings({});
    }
  }, []);

  useEffect(() => {
    let alive = true;
    const loadOnce = async () => {
      try {
        const state = await api.state();
        if (alive) {
          setBindings((state.bindings?.button_bindings ?? {}) as Record<
            string,
            unknown[]
          >);
          setCycleTarget(state.cycle_target ?? "");
        }
      } catch {
        if (alive) setBindings({});
      }
    };
    void loadOnce();
    return () => {
      alive = false;
    };
  }, []);

  // The stream pushes every key as it arrives, so the list is live.
  useAppEvents(
    (event) => {
      const name = event.name;
      if (!name) return;
      setPressed(name);
      void load();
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
    if (!pressed) return;
    const timer = window.setTimeout(() => setPressed(""), 900);
    return () => window.clearTimeout(timer);
  }, [pressed]);

  return (
    <div className="grid grid--two">
      <Card
        title={t("monitor.title")}
        hint={t("monitor.hint")}
        aside={
          <Pill tone={keys.length > 0 ? "ok" : "idle"}>
            {keys.length > 0 ? t("monitor.received") : t("monitor.waiting")}
          </Pill>
        }
      >
        <div className="remote">
          <RemoteMap
            selected={pressed}
            bindings={bindings as never}
            onSelect={(button) => setPressed(button)}
          />
        </div>
        {pressed ? (
          <div className="mapping__path" style={{ marginTop: 14 }}>
            {pressed}
            {keys[0]?.usage ? ` · ${keys[0].usage}` : ""}
          </div>
        ) : (
          <p className="muted" style={{ marginTop: 14 }}>
            {t("monitor.empty")}
          </p>
        )}

        <div className="hintbox">
          <span className="hintbox__mark" aria-hidden="true">
            ⌘
          </span>
          <span className="hintbox__text">
            <span className="hintbox__title">{t("monitor.bluetoothReset")}</span>
            <span className="hintbox__hint">{t("monitor.bluetoothResetHint")}</span>
          </span>
        </div>
      </Card>

      <Card title={t("monitor.history")}>
        {keys.length > 0 ? (
          <div className="monitor">
            {keys.map((key, index) => (
              <div
                className={`monitor__row${
                  index === 0 ? " monitor__row--latest" : ""
                }`}
                key={`${key.at}-${key.usage}-${index}`}
              >
                <span className="monitor__name">{key.name}</span>
                <span className="monitor__usage mono">{key.usage}</span>
                <span className="monitor__output">
                  {outputFor(
                    bindings,
                    key.name,
                    t("preset.cycleAction"),
                    cycleTarget
                  ) || t("monitor.noOutput")}
                </span>
                <span className="monitor__at mono">{key.at}</span>
              </div>
            ))}
          </div>
        ) : (
          <p className="muted">{t("monitor.empty")}</p>
        )}
      </Card>
    </div>
  );
}
