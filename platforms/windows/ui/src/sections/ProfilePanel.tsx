import { useCallback, useEffect, useState } from "react";
import { api, type CustomPreset } from "../api/client";
import { useI18n } from "../i18n";
import { Card, Pill } from "../components/Primitives";

export interface PresetInfo {
  presets: string[];
  active: string;
  custom?: CustomPreset[];
}

export interface SwitchTarget {
  target: string;
  launch: boolean;
}

/**
 * The profiles of the remote.  The profile that the switch key activates is
 * chosen here in the window, so the remote itself never has to ask.
 */
export function ProfilePanel({
  active,
  onChanged,
  notify,
}: {
  active: string;
  onChanged: () => void;
  notify: (message: string, tone: "ok" | "error") => void;
}) {
  const { t } = useI18n();
  const [presets, setPresets] = useState<string[]>([]);
  const [custom, setCustom] = useState<CustomPreset[]>([]);
  const [target, setTarget] = useState("");
  const [launch, setLaunch] = useState(false);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const info = await api.presets();
      setPresets(info.presets);
      setCustom(info.custom ?? []);
      const setting = await api.switchTarget();
      setTarget(setting.target);
      setLaunch(setting.launch);
    } catch (error) {
      // The panel would look empty without a reason.
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    }
  }, [notify, t]);

  useEffect(() => {
    void load();
  }, [load]);

  const run = async (action: () => Promise<void>) => {
    setBusy(true);
    try {
      await action();
      await load();
      onChanged();
    } catch (error) {
      // A refused change must be shown, not swallowed.
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    } finally {
      setBusy(false);
    }
  };

  const activate = (preset: string) =>
    run(async () => {
      await api.activatePreset(preset);
      notify(`${t("preset.switched")}: ${preset}`, "ok");
    });

  const saveTarget = (nextTarget: string, nextLaunch: boolean) =>
    run(async () => {
      await api.setSwitchTarget(nextTarget, nextLaunch);
    });

  const remove = (preset: CustomPreset) =>
    run(async () => {
      await api.deletePreset(preset.id);
    });

  const create = () =>
    run(async () => {
      const name = window.prompt(t("preset.newName"), t("preset.newName"));
      if (!name) return;
      await api.createPreset(name);
    });

  const rename = (preset: CustomPreset) =>
    run(async () => {
      const name = window.prompt(t("preset.rename"), preset.name);
      if (!name) return;
      await api.renamePreset(preset.id, name);
    });

  const nameOf = (id: string) =>
    custom.find((item) => item.id === id)?.name ?? id;

  return (
    <Card
      title={t("preset.title")}
      hint={t("preset.hint")}
      aside={<Pill tone={active ? "ok" : "idle"}>{nameOf(active)}</Pill>}
    >
      <p className="field__label">{t("preset.choose")}</p>
      <div className="actions">
        {presets.map((preset) => (
          <button
            key={preset}
            className={`actions__button${
              preset === active ? " actions__button--active" : ""
            }`}
            onClick={() => activate(preset)}
            disabled={busy}
          >
            {nameOf(preset)}
          </button>
        ))}
        <button className="btn btn--small" onClick={create} disabled={busy}>
          {t("preset.create")}
        </button>
        <button className="btn btn--small" onClick={() => void load()} disabled={busy}>
          {t("common.retry")}
        </button>
      </div>

      <div className="switchtarget">
        <div className="switchtarget__head">
          <span className="field__label">{t("preset.switchTarget")}</span>
          <span className="switchtarget__hint">{t("preset.switchTargetHint")}</span>
        </div>
        <div className="actions">
          {presets.map((preset) => (
            <button
              key={preset}
              className={`actions__button${
                preset === target ? " actions__button--active" : ""
              }`}
              onClick={() => saveTarget(preset, launch)}
              disabled={busy}
            >
              {nameOf(preset)}
            </button>
          ))}
        </div>
        <label className="picker__launch" style={{ marginTop: 12 }}>
          <input
            type="checkbox"
            checked={launch}
            onChange={(event) => saveTarget(target, event.target.checked)}
            disabled={busy}
          />
          <span>
            {t("preset.launchAfter")}{" "}
            <span className="muted">{t("preset.launchAfterHint")}</span>
          </span>
        </label>
      </div>

      {custom.length > 0 ? (
        <div className="actions" style={{ marginTop: 14 }}>
          {custom.map((preset) => (
            <span className="preset__entry" key={preset.id}>
              <button
                className="preset__name"
                onClick={() => activate(preset.id)}
                disabled={busy}
              >
                {preset.name}
              </button>
              <button
                className="preset__tool"
                onClick={() => rename(preset)}
                disabled={busy}
                title={t("preset.rename")}
              >
                ✎
              </button>
              <button
                className="preset__tool"
                onClick={() => remove(preset)}
                disabled={busy}
                title={t("preset.delete")}
              >
                ✕
              </button>
            </span>
          ))}
        </div>
      ) : null}
    </Card>
  );
}
