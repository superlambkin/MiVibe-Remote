import { useI18n } from "../i18n";
import { Card } from "../components/Primitives";
import type { AppConfig } from "../api/client";

export function AboutSection({ config }: { config: AppConfig | null }) {
  const { t } = useI18n();

  return (
    <Card title={t("about.title")}>
      <div className="statgrid">
        <div className="stat">
          <div className="stat__label">{t("about.version")}</div>
          <div className="stat__value mono">{config?.version ?? "0.1.21"}</div>
        </div>
        <div className="stat">
          <div className="stat__label">{t("about.license")}</div>
          <div className="stat__value mono">GPL-3.0</div>
        </div>
        <div className="stat">
          <div className="stat__label">{t("about.upstream")}</div>
          <div className="stat__value mono" style={{ fontSize: 13 }}>
            wyuzhi/MiVibe-Remote
          </div>
        </div>
      </div>
      <p className="muted" style={{ marginTop: 18 }}>
        {t("about.note")}
      </p>
    </Card>
  );
}
