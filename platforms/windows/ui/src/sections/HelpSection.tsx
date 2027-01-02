import { useEffect, useRef, useState } from "react";
import { api, type AppConfig } from "../api/client";
import { useI18n } from "../i18n";
import { useApiCall } from "../components/useApiCall";
import { Card, Field, Pill } from "../components/Primitives";
import { RELEASE_HISTORY } from "../releaseHistory";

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
  const { busy, run } = useApiCall(notify);
  const [draft, setDraft] = useState<AppConfig>(config ?? {});
  // 触っていない間は、あとから来た設定に追従する。最初の 1 回しか
  // 合わせないと、設定が届く前に保存したときに空の設定を送ってしまう。
  const edited = useRef(false);
  useEffect(() => {
    if (!edited.current) {
      setDraft(config ?? {});
    }
  }, [config]);

  const current = config ?? {};
  const dirty =
    Number(draft.gain_db ?? 10) !== Number(current.gain_db ?? 10) ||
    String(draft.active_preset ?? "codex") !== String(current.active_preset ?? "codex") ||
    String(draft.address ?? "") !== String(current.address ?? "");

  const discard = () => {
    edited.current = false;
    setDraft(current);
  };

  const save = async () => {
    await run(async () => {
      await api.saveConfig(draft);
      edited.current = false;
      onConfigChange(draft);
      notify(t("buttons.saved"), "ok");
    });
  };

  const restartBridge = async () => {
    await run(async () => {
      await api.restartBridge();
      notify(t("settings.bridgeRestarted"), "ok");
    });
  };

  return (
    <div className="help-page">
      <div className="help-top-grid">
        <Card title={t("about.title")}>
          <div className="statgrid">
            <div className="stat">
              <div className="stat__label">{t("about.version")}</div>
              <div className="stat__value mono">
                {current.version ?? "0.1.21"}
              </div>
            </div>
            <div className="stat">
              <div className="stat__label">{t("settings.address")}</div>
              <div className="stat__value mono" style={{ fontSize: 13 }}>
                {current.address ?? "—"}
              </div>
            </div>
          </div>
          <p className="muted" style={{ marginTop: 10, marginBottom: 0, fontSize: 12.5 }}>
            {t("about.note")}
          </p>
        </Card>

        <Card
          title={t("help.edit")}
          hint={t("help.editHint")}
          aside={dirty ? <Pill tone="warn">未保存</Pill> : undefined}
        >
          <div className="row">
            <Field label={t("settings.gain")}>
              <input
                className="input"
                type="number"
                step="0.5"
                value={draft.gain_db ?? 10}
                onChange={(event) => {
                  if (event.target.value === "") return;
                  edited.current = true;
                  setDraft({ ...draft, gain_db: Number(event.target.value) });
                }}
              />
            </Field>
            <Field label={t("settings.preset")}>
              <input
                className="input"
                value={draft.active_preset ?? "codex"}
                onChange={(event) => {
                  edited.current = true;
                  setDraft({ ...draft, active_preset: event.target.value });
                }}
              />
            </Field>
            <Field label={t("settings.address")}>
              <input
                className="input input--mono"
                value={draft.address ?? ""}
                onChange={(event) => {
                  edited.current = true;
                  setDraft({ ...draft, address: event.target.value });
                }}
              />
            </Field>
          </div>
          <div className="actions" style={{ marginTop: 12 }}>
            {dirty ? (
              <>
                <button
                  className="btn btn--primary btn--small"
                  onClick={save}
                  disabled={busy}
                >
                  {t("buttons.save")}
                </button>
                <button
                  className="btn btn--small"
                  onClick={discard}
                  disabled={busy}
                >
                  {t("common.discard")}
                </button>
              </>
            ) : null}
            <button className="btn btn--small" onClick={restartBridge} disabled={busy}>
              {t("settings.restartBridge")}
            </button>
          </div>
        </Card>
      </div>

      <div className="help-split">
        <Card title={t("help.guide")} hint={t("help.guideHint")}>
          <div className="guide guide--compact">
            {(
              [
                ["buttons", t("help.guide.buttons"), t("help.guide.buttonsText")],
                ["presets", t("help.guide.presets"), t("help.guide.presetsText")],
                ["glass", t("help.guide.glass"), t("help.guide.glassText")],
                ["settings", t("help.guide.settings"), t("help.guide.settingsText")],
                ["doctor", t("help.guide.doctor"), t("help.guide.doctorText")],
                ["monitor", t("help.guide.monitor"), t("help.guide.monitorText")],
                ["status", t("help.guide.status"), t("help.guide.statusText")],
                ["tray", t("help.guide.tray"), t("help.guide.trayText")],
                ["power", t("help.guide.power"), t("help.guide.powerText")],
              ] as [string, string, string][]
            ).map(([id, title, text]) => (
              <div className="guide__item" key={id}>
                <span className="guide__title">{title}</span>
                <span className="guide__text">{text}</span>
              </div>
            ))}
          </div>
        </Card>

        <Card title={t("help.history")} hint={t("help.historyHint")}>
          <div className="release-list">
            {RELEASE_HISTORY.map((note) => (
              <div className="release" key={note.version}>
                <div className="release__head">
                  <span className="release__version mono">{note.version}</span>
                  <span className="release__date mono">{note.date}</span>
                </div>
                <div className="release__groups">
                  <div className="release__group">
                    <span className="release__label">{t("help.added")}</span>
                    <ul>
                      {note.added.map((item) => (
                        <li key={item}>{item}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="release__group">
                    <span className="release__label">{t("help.improved")}</span>
                    <ul>
                      {note.improved.map((item) => (
                        <li key={item}>{item}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="release__group">
                    <span className="release__label">{t("help.fixed")}</span>
                    <ul>
                      {note.fixed.map((item) => (
                        <li key={item}>{item}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
