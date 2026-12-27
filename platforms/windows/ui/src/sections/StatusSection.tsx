import { useI18n } from "../i18n";
import { Card, Pill } from "../components/Primitives";
import type { AppState } from "../api/client";

export function StatusSection({ state }: { state: AppState | null }) {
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

      {state?.logs?.map((entry) => (
        <Card
          key={entry.name}
          title={`${t("status.logs")} · ${entry.name}`}
        >
          <div className="log">{entry.lines.join("\n")}</div>
        </Card>
      ))}
    </div>
  );
}
