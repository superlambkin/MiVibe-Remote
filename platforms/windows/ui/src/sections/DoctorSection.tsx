import { useCallback, useEffect, useState } from "react";
import { api, type DoctorReport } from "../api/client";
import { useI18n } from "../i18n";
import { Card, Pill } from "../components/Primitives";

export function DoctorSection() {
  const { t } = useI18n();
  const [report, setReport] = useState<DoctorReport | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setBusy(true);
    try {
      setReport(await api.doctor());
    } catch {
      setReport(null);
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const toneOf = (status: string) =>
    status === "ok" ? "ok" : status === "warn" ? "warn" : "fail";

  return (
    <Card
      title={t("doctor.title")}
      hint={t("doctor.hint")}
      aside={
        <button className="btn btn--small" onClick={load} disabled={busy}>
          {busy ? t("common.loading") : t("doctor.refresh")}
        </button>
      }
    >
      {report ? (
        <>
          {report.items.map((item) => (
            <div className="doctor__row" key={item.name}>
              <div>
                <Pill tone={toneOf(item.status)}>
                  {item.status === "ok"
                    ? t("doctor.ok")
                    : item.status === "warn"
                    ? t("doctor.warn")
                    : t("doctor.fail")}
                </Pill>
                <div className="doctor__name" style={{ marginTop: 7 }}>
                  {item.name}
                </div>
              </div>
              <div>
                <div className="doctor__detail">{item.detail}</div>
                {item.hint ? (
                  <div className="doctor__hint">{item.hint}</div>
                ) : null}
              </div>
            </div>
          ))}
          <div className="actions" style={{ marginTop: 16 }}>
            <Pill tone="ok">ok {report.ok}</Pill>
            <Pill tone="warn">warn {report.warn}</Pill>
            <Pill tone="fail">fail {report.fail}</Pill>
          </div>
        </>
      ) : (
        <p className="muted">{t("common.loading")}</p>
      )}
    </Card>
  );
}
