import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import { useI18n } from "../i18n";
import { Pill } from "../components/Primitives";

export interface CustomPreset {
  id: string;
  name: string;
}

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
 * The profile picker.  It opens in its own window when a button carries the
 * profile switch action, so the remote can choose a profile without the
 * main window taking the focus.
 */
export function PresetPicker({
  onClose,
}: {
  onClose?: () => void;
}) {
  const { t } = useI18n();
  const [presets, setPresets] = useState<string[]>([]);
  const [custom, setCustom] = useState<CustomPreset[]>([]);
  const [active, setActive] = useState("");
  const [launch, setLaunch] = useState(false);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const info = await api.presets();
      setPresets(info.presets);
      setCustom(info.custom ?? []);
      setActive(info.active);
    } catch {
      setPresets([]);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const choose = async (preset: string) => {
    setBusy(true);
    try {
      const result = await api.activatePreset(preset, launch);
      setActive(result.preset);
      onClose?.();
    } finally {
      setBusy(false);
    }
  };

  const remove = async (preset: CustomPreset) => {
    setBusy(true);
    try {
      await api.deletePreset(preset.id);
      await load();
    } finally {
      setBusy(false);
    }
  };

  const nameOf = (id: string) =>
    custom.find((item) => item.id === id)?.name ?? id;

  return (
    <div className="picker">
      <h1 className="picker__title">{t("preset.pickerTitle")}</h1>
      <p className="picker__hint">{t("preset.pickerHint")}</p>

      <div className="picker__list">
        {presets.map((preset) => (
          <button
            key={preset}
            className={`picker__item${
              preset === active ? " picker__item--active" : ""
            }`}
            onClick={() => choose(preset)}
            disabled={busy}
          >
            <span>{nameOf(preset)}</span>
            {preset === active ? <Pill tone="ok">{t("preset.active")}</Pill> : null}
            {custom.some((item) => item.id === preset) ? (
              <span
                className="picker__remove"
                role="button"
                tabIndex={0}
                onClick={(event) => {
                  event.stopPropagation();
                  void remove(custom.find((item) => item.id === preset)!);
                }}
                onKeyDown={(event) => {
                  if (event.key === "Enter" || event.key === " ") {
                    event.stopPropagation();
                    event.preventDefault();
                    void remove(custom.find((item) => item.id === preset)!);
                  }
                }}
              >
                ✕
              </span>
            ) : null}
          </button>
        ))}
      </div>

      <label className="picker__launch">
        <input
          type="checkbox"
          checked={launch}
          onChange={(event) => setLaunch(event.target.checked)}
        />
        <span>
          {t("preset.launchAfter")}{" "}
          <span className="muted">{t("preset.launchAfterHint")}</span>
        </span>
      </label>
    </div>
  );
}
