import { useI18n } from "../i18n";
import { Card, Pill } from "../components/Primitives";
import { copyText } from "../components/clipboard";
import { api, type AppState } from "../api/client";
import { errorWords } from "../components/errorWords";

export function StatusSection({
  state,
  notify,
  onChanged,
}: {
  state: AppState | null;
  notify: (message: string, tone: "ok" | "error") => void;
  onChanged?: () => void;
}) {
  const { t } = useI18n();
  const status = state?.status ?? {};

  const cards = [
    {
      label: t("status.bridge"),
      alive: Boolean(status.bridge_alive),
    },
    {
      label: t("status.audio"),
      alive: Boolean(status.audio_alive),
    },
  ];

  // The battery of the remote and of the glasses, when they are read.
  const battery = state?.battery ?? {};
  // The remote answers with its battery, so the two go together.
  const remoteOf = (level: number | null | undefined) =>
    typeof level === "number"
      ? `${t("status.connected")} · ${level}%`
      : `${t("status.notConnected")} · —`;
  // The battery of the glasses, on its own.  Whether they answer over
  // Bluetooth is another thing, and it is told apart.
  const batteryOf = (level: number | null | undefined) =>
    typeof level === "number" ? `${level}%` : "—";

  // Whether the glasses answer over Bluetooth.  None means they have
  // not been asked yet.
  const glassesBluetooth = state?.glasses_bluetooth;
  // The network of the glasses, as the bridge told it.
  const glassesWifi = state?.glasses_wifi;

  // Ask the glasses for a new answer, and show it.
  const refreshTheGlasses = async () => {
    try {
      await api.refreshGlasses();
      notify(t("status.refreshGlassesDone"), "ok");
      onChanged?.();
    } catch (error) {
      notify(errorWords(t, error), "error");
    }
  };

  const copy = async (name: string, text: string) => {
    const copied = await copyText(text);
    if (copied) {
      notify(`${t("status.copied")}: ${name}`, "ok");
      return;
    }
    notify(
      `${t("common.error")}: ${t("status.copyFailed")}`,
      "error"
    );
  };

  const clear = async (name: string) => {
    if (!window.confirm(t("status.clearConfirm").replace("{name}", name))) {
      return;
    }
    try {
      await api.clearLog(name);
      notify(`${t("status.cleared")}: ${name}`, "ok");
      onChanged?.();
    } catch (error) {
      notify(
        errorWords(t, error),
        "error"
      );
    }
  };

  return (
    <div>
      <Card title={t("status.title")}>
        <div className="statgrid">
          {cards.map((card) => (
            <div className="stat" key={card.label}>
              <div className="stat__label">{card.label}</div>
              <div className="stat__value">
                <Pill tone={card.alive ? "ok" : "idle"}>
                  {card.alive ? t("status.running") : t("status.stopped")}
                </Pill>
              </div>
            </div>
          ))}
          <div className="stat">
            <div className="stat__label">{t("status.batteryRemote")}</div>
            <div className="stat__value mono" style={{ fontSize: 14 }}>
              {remoteOf(battery.remote)}
            </div>
          </div>
          <div className="stat">
            <div className="stat__label">{t("status.batteryGlasses")}</div>
            <div className="stat__value mono" style={{ fontSize: 14 }}>
              {batteryOf(battery.glasses)}
            </div>
          </div>
          <div
            className="stat stat--clickable"
            onClick={() => void refreshTheGlasses()}
            title={t("status.refreshGlassesHint")}
          >
            <div className="stat__label">{t("status.bluetoothGlasses")}</div>
            <div className="stat__value">
              <Pill tone={glassesBluetooth ? "ok" : "idle"}>
                {glassesBluetooth === null || glassesBluetooth === undefined
                  ? t("status.unknown")
                  : glassesBluetooth
                    ? t("status.connected")
                    : t("status.notConnected")}
              </Pill>
            </div>
          </div>
          <div
            className="stat stat--clickable"
            onClick={() => void refreshTheGlasses()}
            title={t("status.refreshGlassesHint")}
          >
            <div className="stat__label">{t("status.wifiGlasses")}</div>
            <div className="stat__value mono" style={{ fontSize: 14 }}>
              {glassesWifi?.connected
                ? `${glassesWifi.ssid || "—"} · ${glassesWifi.interface || "—"}`
                : t("status.notConnected")}
            </div>
          </div>
          <div className="stat">
            <div className="stat__label">{t("status.tap")}</div>
            <div className="stat__value">
              <Pill tone="ok">13 usages</Pill>
            </div>
          </div>
          <div className="stat">
            <div className="stat__label">{t("settings.address")}</div>
            <div className="stat__value mono" style={{ fontSize: 14 }}>
              {state?.config?.address ?? "—"}
            </div>
          </div>
        </div>
      </Card>

      {state?.logs?.map((entry) => {
        const text = entry.lines.join("\n");
        // The log of the glasses carries the folder in its name, so the
        // screen can say whose log it is.
        const isGlasses = entry.name.startsWith("AIGlasses/");
        const fileName = isGlasses ? entry.name.slice("AIGlasses/".length) : entry.name;
        return (
          <Card
            key={entry.name}
            title={
              isGlasses
                ? `${t("status.logs")} · ${t("status.glassesLog")} · ${fileName}`
                : `${t("status.logs")} · ${fileName}`
            }
            aside={
              <span className="logtools">
                <button
                  className="logtool"
                  onClick={() => void copy(entry.name, text)}
                  title={t("status.copyHint")}
                >
                  ⧉ {t("status.copy")}
                </button>
                <button
                  className="logtool logtool--danger"
                  onClick={() => void clear(entry.name)}
                  title={t("status.clearHint")}
                >
                  ✕ {t("status.clear")}
                </button>
              </span>
            }
          >
            <div className="log">{text}</div>
          </Card>
        );
      })}
    </div>
  );
}
