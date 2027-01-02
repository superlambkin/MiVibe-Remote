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
      className="modal-backdrop wifi-prompt-backdrop"
    >
      <div className="modal wifi-prompt">
        <div className="wifi-prompt__badge">AI GLASSES · AUTO LINK</div>
        <h2 id="glasses-wifi-prompt-title" className="modal__title">
          {t("glass.btPromptTitle")}
        </h2>
        <p className="modal__message">{t(bodyKey)}</p>
        {!busy && countdownSec > 0 ? (
          <p
            data-testid="glasses-prompt-countdown"
            className="wifi-prompt__countdown num"
          >
            {countdownText}
          </p>
        ) : null}
        <p className="wifi-prompt__hint">{t("glass.btPromptSettingsHint")}</p>
        <div className="modal__actions">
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
