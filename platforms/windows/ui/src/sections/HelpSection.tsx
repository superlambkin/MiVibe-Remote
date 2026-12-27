import { useState } from "react";
import { api, type AppConfig } from "../api/client";
import { useI18n } from "../i18n";
import { Card, Field } from "../components/Primitives";

interface HelpSectionProps {
  config: AppConfig | null;
  onConfigChange: (config: AppConfig) => void;
  notify: (message: string, tone: "ok" | "error") => void;
}

export function HelpSection({
  config,
  onConfigChange,
  notify,
}: HelpSectionProps) {
  const { t } = useI18n();
  const [busy, setBusy] = useState(false);
  const [draft, setDraft] = useState<AppConfig>(config ?? {});

  const current = config ?? {};

  const save = async () => {
    setBusy(true);
    try {
      await api.saveConfig(draft);
      onConfigChange(draft);
      notify(t("buttons.saved"), "ok");
    } catch (error) {
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    } finally {
      setBusy(false);
    }
  };

  const restartBridge = async () => {
    setBusy(true);
    try {
      await api.restartBridge();
      notify(t("settings.bridgeRestarted"), "ok");
    } catch (error) {
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <Card title={t("about.title")}>
        <div className="statgrid">
          <div className="stat">
            <div className="stat__label">{t("about.version")}</div>
            <div className="stat__value mono">
              {current.version ?? "0.1.21"}
            </div>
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
          <div className="stat">
            <div className="stat__label">{t("settings.address")}</div>
            <div className="stat__value mono" style={{ fontSize: 13 }}>
              {current.address ?? "—"}
            </div>
          </div>
        </div>
        <p className="muted" style={{ marginTop: 18 }}>
          {t("about.note")}
        </p>
      </Card>

      <Card title={t("help.edit")} hint={t("help.editHint")}>
        <div className="row">
          <Field label={t("settings.gain")}>
            <input
              className="input"
              type="number"
              step="0.5"
              value={draft.gain_db ?? 10}
              onChange={(event) =>
                setDraft({ ...draft, gain_db: Number(event.target.value) })
              }
            />
          </Field>
          <Field label={t("settings.preset")}>
            <input
              className="input"
              value={draft.active_preset ?? "codex"}
              onChange={(event) =>
                setDraft({ ...draft, active_preset: event.target.value })
              }
            />
          </Field>
          <Field label={t("settings.address")}>
            <input
              className="input input--mono"
              value={draft.address ?? ""}
              onChange={(event) =>
                setDraft({ ...draft, address: event.target.value })
              }
            />
          </Field>
        </div>
        <div className="actions" style={{ marginTop: 18 }}>
          <button
            className="btn btn--primary"
            onClick={save}
            disabled={busy}
          >
            {t("buttons.save")}
          </button>
          <button className="btn" onClick={restartBridge} disabled={busy}>
            {t("settings.restartBridge")}
          </button>
        </div>
      </Card>
    </div>
  );
}
