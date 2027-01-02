import { useCallback, useEffect, useState } from "react";
import { api, type DoctorReport } from "../api/client";
import { useI18n } from "../i18n";
import { Card, Pill } from "../components/Primitives";

export function DoctorSection() {
  const { t } = useI18n();
  const [report, setReport] = useState<DoctorReport | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async (refresh = false) => {
    setBusy(true);
    try {
      setReport(await api.doctor(refresh));
    } catch {
      setReport(null);
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  // The report is made in the background of the program, so the screen
  // is looked at again now and then to show what changed.
  useEffect(() => {
    const timer = window.setInterval(() => {
      void load();
    }, 10000);
    return () => window.clearInterval(timer);
  }, [load]);

  const toneOf = (status: string) =>
    status === "ok" ? "ok" : status === "warn" ? "warn" : "fail";

  // The check details arrive with a key and its parameters, so the report
  // reads in the language of the window.
  const hintOf = (item: DoctorReport["items"][number]) => {
    if (!item.hint_key) return item.hint;
    const template = t(item.hint_key as Parameters<typeof t>[0]);
    if (!template || template === item.hint_key) return item.hint;
    return template;
  };
  const detailOf = (item: DoctorReport["items"][number]) => {
    if (!item.detail_key) return item.detail;
    const template = t(item.detail_key as Parameters<typeof t>[0]);
    if (!template || template === item.detail_key) return item.detail;
    return Object.entries(item.params ?? {}).reduce(
      (text, [key, value]) => text.replace(`{${key}}`, String(value)),
      template
    );
  };

  // The pairing and the removal of a device is the work of Windows, so
  // the screen leads the user to the place where it is done.
  const openBluetoothSettings = async () => {
    setBusy(true);
    try {
      await api.openBluetoothSettings();
    } catch {
      // The settings of Windows may not be there.
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card
      title={t("doctor.title")}
      hint={t("doctor.hint")}
      aside={
        <button className="btn btn--small" onClick={() => void load(true)} disabled={busy}>
          {busy ? t("common.loading") : t("doctor.refresh")}
        </button>
      }
    >
      {report ? (
        <>
          <div className="doctor-grid">
            {report.items.map((item) => (
              <div className="doctor__row doctor__row--tile" key={item.name}>
                <div>
                  <Pill tone={toneOf(item.status)}>
                    {item.status === "ok"
                      ? t("doctor.ok")
                      : item.status === "warn"
                      ? t("doctor.warn")
                      : t("doctor.fail")}
                  </Pill>
                  <div className="doctor__name" style={{ marginTop: 6 }}>
                    {t(
                      `doctor.${item.key}` as Parameters<typeof t>[0]
                    ) ?? item.name}
                  </div>
                </div>
                <div>
                  <div className="doctor__detail">{detailOf(item)}</div>
                  {item.hint ? (
                    <div className="doctor__hint">{hintOf(item)}</div>
                  ) : null}
                </div>
              </div>
            ))}
          </div>
          <div className="actions" style={{ marginTop: 12 }}>
            <Pill tone="ok">ok {report.ok}</Pill>
            <Pill tone="warn">warn {report.warn}</Pill>
            <Pill tone="fail">fail {report.fail}</Pill>
            <button
              className="btn btn--small"
              onClick={() => void openBluetoothSettings()}
              disabled={busy}
              title={t("doctor.bluetoothSettingsHint")}
            >
              {t("doctor.bluetoothSettings")}
            </button>
          </div>
        </>
      ) : (
        <p className="muted">{t("common.loading")}</p>
      )}
    </Card>
  );
}
