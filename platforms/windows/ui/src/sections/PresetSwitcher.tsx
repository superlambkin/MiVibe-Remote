import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import { useI18n } from "../i18n";
import { Card, Pill } from "../components/Primitives";

export interface PresetInfo {
  presets: string[];
  active: string;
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
  const [foreground, setForeground] = useState<ForegroundInfo | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const info = await api.presets();
      setPresets(info.presets);
    } catch {
      setPresets([]);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const activate = async (preset: string) => {
    setBusy(true);
    try {
      await api.activatePreset(preset);
      onChanged();
      await load();
    } finally {
      setBusy(false);
    }
  };

  const follow = async () => {
    setBusy(true);
    try {
      const info = await api.foreground();
      setForeground(info);
      if (info.profile) {
        await api.activatePreset(info.profile);
        onChanged();
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card
      title={t("preset.title")}
      hint={t("preset.hint")}
      aside={
        <Pill tone={active ? "ok" : "idle"}>{active || "—"}</Pill>
      }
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
            {preset}
          </button>
        ))}
        <button
          className="btn btn--small"
          onClick={follow}
          disabled={busy}
        >
          {t("preset.follow")}
        </button>
      </div>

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
