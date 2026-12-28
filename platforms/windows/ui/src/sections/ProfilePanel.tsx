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
  preset?: string;
}

/**
 * The profiles of the remote on the key assignment screen.
 *
 * Only the switch itself belongs here: the profile that is used now and
 * the one that the user picks.  The details of every profile live in the
 * screen of the profile settings.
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
  const [names, setNames] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const info = await api.presets();
      setPresets(info.presets);
      setCustom(info.custom ?? []);
      setNames(info.names ?? {});
    } catch (error) {
      // The panel would look empty without a reason.
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    }
  }, [notify, t]);

  useEffect(() => {
    void load();
  }, [load]);

  const activate = async (preset: string) => {
    setBusy(true);
    try {
      await api.activatePreset(preset);
      notify(`${t("preset.switched")}: ${preset}`, "ok");
      await load();
      onChanged();
    } catch (error) {
      // A refused change must be shown, not swallowed.
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    } finally {
      setBusy(false);
    }
  };

  // The name of a profile: the factory knows its own, and the user can
  // name the profiles of their own.
  const nameOf = (id: string) =>
    names[id] ?? custom.find((item) => item.id === id)?.name ?? id;

  const openSettings = () => {
    window.location.hash = "presets";
  };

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
            onClick={() => void activate(preset)}
            disabled={busy}
          >
            {nameOf(preset)}
          </button>
        ))}
        <button
          className="btn btn--small"
          onClick={openSettings}
          disabled={busy}
          title={t("preset.detailTitle")}
        >
          {t("preset.detailTitle")}
        </button>
        <button
          className="btn btn--small"
          onClick={() => void load()}
          disabled={busy}
        >
          {t("common.retry")}
        </button>
      </div>
    </Card>
  );
}
