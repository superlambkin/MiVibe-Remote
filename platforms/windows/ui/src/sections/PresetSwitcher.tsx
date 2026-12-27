import { useCallback, useEffect, useState } from "react";
import { api, type CustomPreset } from "../api/client";
import { useI18n } from "../i18n";
import { Card, Pill } from "../components/Primitives";

export interface PresetInfo {
  presets: string[];
  active: string;
  custom?: CustomPreset[];
}

export interface ForegroundInfo {
  process: string;
  title: string;
  executable: string;
  profile: string | null;
  presets: string[];
}

/**
 * The profile switcher: every application can carry its own mapping, and
 * the window can follow the application that currently has the focus.
 * Custom profiles can be created, renamed and removed here.
 */
export function PresetSwitcher({
  active,
  onChanged,
}: {
  active: string;
  onChanged: () => void;
}) {
  const { t } = useI18n();
  const [presets, setPresets] = useState<string[]>([]);
  const [custom, setCustom] = useState<CustomPreset[]>([]);
  const [foreground, setForeground] = useState<ForegroundInfo | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const info = await api.presets();
      setPresets(info.presets);
      setCustom(info.custom ?? []);
    } catch {
      setPresets([]);
      setCustom([]);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const run = async (action: () => Promise<void>) => {
    setBusy(true);
    try {
      await action();
      await load();
      onChanged();
    } finally {
      setBusy(false);
    }
  };

  const activate = (preset: string) =>
    run(async () => {
      await api.activatePreset(preset);
    });

  const follow = () =>
    run(async () => {
      const info = await api.foreground();
      setForeground(info);
      if (info.profile) {
        await api.activatePreset(info.profile);
      }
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

  const remove = (preset: CustomPreset) =>
    run(async () => {
      if (!window.confirm(t("preset.deleteConfirm"))) return;
      await api.deletePreset(preset.id);
    });

  const nameOf = (id: string) =>
    custom.find((item) => item.id === id)?.name ?? id;

  return (
    <Card
      title={t("preset.title")}
      hint={t("preset.hint")}
      aside={<Pill tone={active ? "ok" : "idle"}>{nameOf(active)}</Pill>}
    >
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
        <button className="btn btn--small" onClick={follow} disabled={busy}>
          {t("preset.follow")}
        </button>
        <button className="btn btn--small" onClick={create} disabled={busy}>
          {t("preset.create")}
        </button>
      </div>

      {custom.length > 0 ? (
        <div className="actions" style={{ marginTop: 12 }}>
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

      {foreground ? (
        <div className="mapping__path" style={{ marginTop: 14 }}>
          {foreground.process || t("preset.unknown")}
          {foreground.title ? ` · ${foreground.title}` : ""}
          {" → "}
          {foreground.profile ?? t("preset.unmapped")}
        </div>
      ) : null}
    </Card>
  );
}
