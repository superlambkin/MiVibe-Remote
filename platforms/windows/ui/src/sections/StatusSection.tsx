import { useEffect, useState } from "react";
import { useI18n } from "../i18n";
import { Card, ConfirmDialog, Pill } from "../components/Primitives";
import { IconLoader, IconRefresh, IconX } from "../components/Icons";
import { copyText } from "../components/clipboard";
import { api, type AppState, type GlassLiveStatus } from "../api/client";
import { errorWords } from "../components/errorWords";

/** Classify a log line so errors and warnings stand out immediately. */
function logLineClass(line: string): string {
  const low = line.toLowerCase();
  const isBenign = /\b(0 errors?|no errors?|error:\s*none|failed=0)\b/.test(low);
  if (
    !isBenign &&
    (/\b(error|traceback|exception|critical|fatal)\b/.test(low) ||
      /timeouterror|winerror|connectionrefused|\bfailed\b|失敗|エラー/.test(low) ||
      (low.includes("error=") && !/error=\s*($|none|""|'')/.test(low)))
  ) {
    return "logline logline--error";
  }
  if (/\b(warning|warn)\b/.test(low) || /retry|timeout|切断|タイムアウト/.test(low)) {
    return "logline logline--warn";
  }
  return "logline";
}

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
  const [liveStatus, setLiveStatus] = useState<GlassLiveStatus | null>(null);
  const [resetting, setResetting] = useState(false);
  const [confirmResetOpen, setConfirmResetOpen] = useState(false);
  const [pendingClearLog, setPendingClearLog] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    const poll = () => {
      void api
        .glassLiveStatus?.()
        .then((st) => {
          if (alive && st) setLiveStatus(st);
        })
        .catch(() => undefined);
    };
    const onLiveEvent = (ev: Event) => {
      const detail = (ev as CustomEvent<GlassLiveStatus>).detail;
      if (alive && detail) setLiveStatus(detail);
    };
    window.addEventListener("mivibe:live", onLiveEvent);
    poll();
    const timer = window.setInterval(poll, 15_000);
    return () => {
      alive = false;
      window.removeEventListener("mivibe:live", onLiveEvent);
      window.clearInterval(timer);
    };
  }, []);

  // The state of the glasses at the moment the error came.  The screen
  // shows it, so a problem can be told from the state that caused it.
  const errorState = liveStatus?.last_error?.state;
  const errorStateText = errorState
    ? [
        `${t("status.batteryGlasses")} ${
          typeof errorState.battery === "number" ? `${errorState.battery}%` : "—"
        }`,
        `${t("status.bluetoothGlasses")} ${
          errorState.bluetooth ? t("status.connected") : t("status.notConnected")
        }`,
        `${t("status.wifiGlasses")} ${
          errorState.wifi_connected ? t("status.connected") : t("status.notConnected")
        }`,
        `${t("status.apHeld")} ${errorState.ble_held ? t("status.yes") : t("status.no")}`,
      ].join(" / ")
    : "";
  const errorReportText = liveStatus?.last_error
    ? [
        `[${liveStatus.last_error.at}] Live ${t("status.liveError")} (${liveStatus.last_error.code}): ${liveStatus.last_error.message}`,
        errorStateText ? `${t("status.errorState")}: ${errorStateText}` : "",
      ]
        .filter(Boolean)
        .join("\n")
    : "";

  const glassLogErrors = (state?.logs ?? [])
    .filter((entry) => entry.name.startsWith("AIGlasses/"))
    .flatMap((entry) => entry.lines)
    .filter((line) => logLineClass(line) === "logline logline--error");
  const latestGlassLogError = glassLogErrors[glassLogErrors.length - 1] ?? "";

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
  const glassesWifi = state?.glasses_wifi;
  const glassesBluetooth =
    state?.glasses_bluetooth === true ||
    glassesWifi?.bluetooth_connected === true ||
    glassesWifi?.ble_held === true
      ? true
      : state?.glasses_bluetooth;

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

  const resetSystem = () => {
    if (resetting) return;
    setConfirmResetOpen(true);
  };

  const executeSystemReset = async () => {
    setConfirmResetOpen(false);
    setResetting(true);
    try {
      const res = await api.resetSystem();
      const glassTag = res.glasses_ok ? "AIグラス OK" : "AIグラス未応答";
      notify(
        `${t("status.systemResetDone")}（audio ${res.audio_pid} / bridge ${res.bridge_pid} / ${glassTag}）`,
        "ok"
      );
      window.dispatchEvent(new CustomEvent("mivibe:state"));
      void api
        .glassLiveStatus?.()
        .then((st) => {
          if (st) {
            setLiveStatus(st);
            window.dispatchEvent(new CustomEvent("mivibe:live", { detail: st }));
          }
        })
        .catch(() => undefined);
      onChanged?.();
    } catch (error) {
      notify(errorWords(t, error), "error");
    } finally {
      setResetting(false);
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

  const clear = (name: string) => {
    setPendingClearLog(name);
  };

  const executeClearLog = async (name: string) => {
    setPendingClearLog(null);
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
      <Card
        title={t("status.title")}
        aside={
          <button
            className="btn btn--danger-outline"
            onClick={() => resetSystem()}
            disabled={resetting}
            title={t("status.systemResetHint")}
            data-testid="system-reset-button"
          >
            {resetting ? (
              <span className="inline-icon-text">
                <IconLoader size={14} /> {t("status.systemResetting")}
              </span>
            ) : (
              <span className="inline-icon-text">
                <IconRefresh size={14} /> {t("status.systemReset")}
              </span>
            )}
          </button>
        }
      >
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
          <div className="stat">
            <div className="stat__label">AI グラス Live チャット</div>
            <div className="stat__value">
              <Pill
                tone={
                  liveStatus?.last_error
                    ? "fail"
                    : liveStatus?.status === "live"
                      ? "ok"
                      : "idle"
                }
              >
                {liveStatus?.last_error
                  ? "ERROR"
                  : liveStatus?.remote_voice_active
                    ? "REMOTE MIC"
                    : liveStatus?.status ?? "offline"}
              </Pill>
            </div>
          </div>
        </div>
        {liveStatus?.last_error ? (
          <div role="alert" className="logline logline--error status-alert">
            [{liveStatus.last_error.at}] Live エラー ({liveStatus.last_error.code}): {liveStatus.last_error.message}
            {errorStateText ? (
              <div style={{ marginTop: 6, opacity: 0.9 }}>
                {t("status.errorState")}: {errorStateText}
              </div>
            ) : null}
            {errorReportText ? (
              <div style={{ marginTop: 6 }}>
                <button
                  className="logtool"
                  onClick={() => void copy("Live", errorReportText)}
                  title={t("status.copyHint")}
                >
                  ⧉ {t("status.errorStateCopy")}
                </button>
              </div>
            ) : null}
          </div>
        ) : null}
        {latestGlassLogError ? (
          <div role="alert" className="logline logline--error status-alert">
            最新ログエラー: {latestGlassLogError}
          </div>
        ) : null}
      </Card>

      <div className="logs-grid">
      {state?.logs?.map((entry) => {
        const text = entry.lines.join("\n");
        const errorCount = entry.lines.filter(
          (line) => logLineClass(line) === "logline logline--error"
        ).length;
        // The log of the glasses carries the folder in its name, so the
        // screen can say whose log it is.
        const isGlasses = entry.name.startsWith("AIGlasses/");
        const fileName = isGlasses ? entry.name.slice("AIGlasses/".length) : entry.name;
        return (
          <Card
            key={entry.name}
            title={
              (isGlasses
                ? `${t("status.logs")} · ${t("status.glassesLog")} · ${fileName}`
                : `${t("status.logs")} · ${fileName}`) +
              (errorCount > 0 ? `（ERROR ${errorCount} 件）` : "")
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
                  <span className="inline-icon-text">
                    <IconX size={12} /> {t("status.clear")}
                  </span>
                </button>
              </span>
            }
          >
            <details className="details-fold" open={errorCount > 0} style={{ marginTop: 0, border: 0, background: "transparent" }}>
              <summary className="details-fold__summary" style={{ padding: "4px 0 8px" }}>
                <span>{errorCount > 0 ? `ログ表示（ERROR ${errorCount} 件）` : `正常ログ（${entry.lines.length} 行・クリックで展開）`}</span>
              </summary>
              <div className="log">
                {entry.lines.map((line, idx) => (
                  <span key={idx} className={logLineClass(line)}>
                    {line}
                  </span>
                ))}
              </div>
            </details>
          </Card>
        );
      })}
      </div>
      <ConfirmDialog
        open={confirmResetOpen}
        title={t("status.systemReset")}
        message={t("status.systemResetConfirm")}
        confirmLabel={t("status.systemReset")}
        danger
        onConfirm={() => void executeSystemReset()}
        onCancel={() => setConfirmResetOpen(false)}
      />
      <ConfirmDialog
        open={pendingClearLog !== null}
        title={t("status.clear")}
        message={pendingClearLog ? t("status.clearConfirm").replace("{name}", pendingClearLog) : ""}
        confirmLabel={t("status.clear")}
        danger
        onConfirm={() => {
          if (pendingClearLog) void executeClearLog(pendingClearLog);
        }}
        onCancel={() => setPendingClearLog(null)}
      />
    </div>
  );
}
