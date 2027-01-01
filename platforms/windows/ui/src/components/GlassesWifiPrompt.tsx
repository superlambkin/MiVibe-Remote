import { useEffect, useRef, useState } from "react";
import { useI18n } from "../i18n";

export function GlassesWifiPrompt({
  busy,
  wifiAlreadyConnected = false,
  countdownSec = 5,
  onConnect,
  onLater,
}: {
  busy: boolean;
  wifiAlreadyConnected?: boolean;
  countdownSec?: number;
  onConnect: () => void;
  onLater: () => void;
}) {
  const { t } = useI18n();
  const [remaining, setRemaining] = useState(countdownSec);
  const firedRef = useRef(false);
  const onConnectRef = useRef(onConnect);
  onConnectRef.current = onConnect;

  useEffect(() => {
    setRemaining(countdownSec);
    firedRef.current = false;
  }, [countdownSec]);

  useEffect(() => {
    if (busy || firedRef.current || countdownSec <= 0) return;
    if (remaining <= 0) {
      firedRef.current = true;
      onConnectRef.current();
      return;
    }
    const timer = window.setTimeout(() => {
      setRemaining((cur) => Math.max(0, cur - 1));
    }, 1000);
    return () => window.clearTimeout(timer);
  }, [busy, countdownSec, remaining]);

  const bodyKey = wifiAlreadyConnected ? "glass.btPromptBodyLiveOnly" : "glass.btPromptBody";
  const countdownText = t("glass.btPromptCountdown").replace("{seconds}", String(remaining));

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="glasses-wifi-prompt-title"
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 1000,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        background: "rgba(0, 0, 0, 0.55)",
        padding: "16px",
      }}
    >
      <div
        style={{
          width: "min(460px, 100%)",
          background: "var(--surface, #1b222c)",
          color: "var(--text, #eef3f7)",
          border: "1px solid var(--border, #334155)",
          borderRadius: "12px",
          padding: "20px",
          boxShadow: "0 16px 40px rgba(0, 0, 0, 0.4)",
          display: "grid",
          gap: "12px",
        }}
      >
        <h2
          id="glasses-wifi-prompt-title"
          style={{ margin: 0, fontSize: "1.05rem" }}
        >
          {t("glass.btPromptTitle")}
        </h2>
        <p style={{ margin: 0, fontSize: "0.9rem", opacity: 0.9 }}>
          {t(bodyKey)}
        </p>
        {!busy && countdownSec > 0 ? (
          <p
            data-testid="glasses-prompt-countdown"
            style={{
              margin: 0,
              fontSize: "0.85rem",
              fontWeight: 600,
              color: "var(--accent, #60a5fa)",
            }}
          >
            {countdownText}
          </p>
        ) : null}
        <div
          style={{
            display: "flex",
            justifyContent: "flex-end",
            gap: "8px",
            marginTop: "4px",
          }}
        >
          <button
            type="button"
            className="btn"
            onClick={() => {
              firedRef.current = true;
              onLater();
            }}
            disabled={busy}
          >
            {t("glass.btPromptLater")}
          </button>
          <button
            type="button"
            className="btn btn--primary"
            onClick={() => {
              firedRef.current = true;
              onConnect();
            }}
            disabled={busy}
          >
            {busy ? t("glass.btPromptConnecting") : t("glass.btPromptConnect")}
          </button>
        </div>
      </div>
    </div>
  );
}
