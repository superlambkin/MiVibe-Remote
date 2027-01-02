import { useEffect, useState } from "react";
import {
  api,
  type AppConfig,
  type AutostartState,
  type VoiceDevice,
} from "../api/client";
import { useI18n } from "../i18n";
import { useApiCall } from "../components/useApiCall";
import { Card, Field, RestartBadge, StickySaveBar, Toggle } from "../components/Primitives";

interface SettingsSectionProps {
  config: AppConfig;
  /** Something was changed, so the settings have to be written. */
  dirty: boolean;
  autostart: AutostartState;
  onConfigChange: (config: AppConfig) => void;
  /** The settings were written, so nothing is changed any more. */
  onConfigSaved?: () => void;
  /** The changes were thrown away. */
  onConfigDiscard?: () => void;
  notify: (message: string, tone: "ok" | "error") => void;
}

export function SettingsSection({
  config,
  dirty,
  autostart,
  onConfigChange,
  onConfigSaved,
  onConfigDiscard,
  notify,
}: SettingsSectionProps) {
  const { t } = useI18n();
  const { busy, run } = useApiCall(notify);
  const voice = config.voice ?? {};
  // The recording devices of Windows, so the user can pick one.
  const [voiceDevices, setVoiceDevices] = useState<VoiceDevice[]>([]);
  // The profiles of the factory and the ones of the user, so a profile is
  // picked and not typed.
  const [presets, setPresets] = useState<string[]>([]);
  const [presetNames, setPresetNames] = useState<Record<string, string>>({});

  useEffect(() => {
    let alive = true;
    void api
      .presets()
      .then((answer) => {
        if (!alive) return;
        const custom = (answer.custom ?? []).map((item) => item.id);
        // The list of the presets already holds the custom ones, and they
        // are given again.  So the same profile is shown twice without
        // this.
        setPresets([...new Set([...answer.presets, ...custom])]);
        setPresetNames(answer.names ?? {});
      })
      .catch(() => {
        if (alive) setPresets([]);
      });
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    void api
      .voiceDevices()
      .then((answer) => setVoiceDevices(answer.devices ?? []))
      .catch(() => setVoiceDevices([]));
  }, []);

  const patchVoice = (values: Partial<NonNullable<AppConfig["voice"]>>) => {
    onConfigChange({
      ...config,
      voice: { ...voice, ...values },
    });
  };

  const save = async () => {
    await run(async () => {
      await api.saveConfig(config);
      onConfigSaved?.();
      notify(t("buttons.saved"), "ok");
    });
  };

  const toggleAutostart = async (enabled: boolean) => {
    await run(async () => {
      const result = await api.setAutostart(enabled);
      notify(
        `${t("settings.autostart")}: ${result.enabled ? t("common.on") : t("common.off")}`,
        "ok"
      );
      window.dispatchEvent(new CustomEvent("mivibe:state"));
    });
  };

  const restartBridge = async () => {
    await run(async () => {
      await api.restartBridge();
      notify(t("settings.bridgeRestarted"), "ok");
    });
  };

  return (
    <div className="settings-page">
      <div className="settings-grid">
        <div className="settings-col">
      <Card title={t("settings.general")}>
        <div className="row">
          <Field label={t("settings.gain")}>
            <input
              className="input"
              type="number"
              step="0.5"
              style={{ maxWidth: 220 }}
              value={config.gain_db ?? 10}
              onChange={(event) => {
                // 空欄を 0 にしない。
                if (event.target.value === "") return;
                onConfigChange({ ...config, gain_db: Number(event.target.value) });
              }}
            />
          </Field>
        </div>
        {/* 「いま使うプリセット」と「起動時のプロファイル」は同じ一覧を
            見せる。横に並べると同じ物が 2 つあるように見えるので、1 行ずつ
            に分ける。 */}
        <Field
          label={t("settings.activePreset")}
          hint={t("settings.activePresetHint")}
        >
          <select
            className="input"
            value={config.active_preset ?? "codex"}
            onChange={(event) =>
              onConfigChange({ ...config, active_preset: event.target.value })
            }
          >
            {presets.map((id) => (
              <option key={id} value={id}>
                {presetNames[id] ?? id}
              </option>
            ))}
          </select>
        </Field>
        <Field
          label={t("settings.startupProfile")}
          hint={t("settings.startupProfileHint")}
        >
          <select
            className="input"
            value={config.startup_profile ?? ""}
            onChange={(event) =>
              onConfigChange({
                ...config,
                startup_profile: event.target.value,
              })
            }
          >
            <option value="">{t("settings.startupProfileCurrent")}</option>
            {presets.map((id) => (
              <option key={id} value={id}>
                {presetNames[id] ?? id}
              </option>
            ))}
          </select>
        </Field>
        <div style={{ marginTop: 16 }}>
          <Toggle
            checked={Boolean(config.raw_mapping_enabled)}
            onChange={(next) =>
              onConfigChange({ ...config, raw_mapping_enabled: next })
            }
            title={t("settings.rawMapping")}
          />
        </div>
      </Card>

      <Card title={t("settings.connection")} aside={<RestartBadge />}>
        <Field label={t("settings.address")}>
          <input
            className="input input--mono"
            value={config.address ?? ""}
            onChange={(event) =>
              onConfigChange({ ...config, address: event.target.value })
            }
          />
        </Field>
        <div className="actions">
          <button className="btn" onClick={restartBridge} disabled={busy}>
            {t("settings.restartBridge")}
          </button>
        </div>
      </Card>

      <Card title={t("settings.system")}>
        <Toggle
          checked={autostart.enabled}
          onChange={toggleAutostart}
          title={t("settings.autostart")}
          hint={t("settings.autostartHint")}
        />
        {autostart.command ? (
          <div className="mapping__path" style={{ marginTop: 10 }}>
            {autostart.command}
          </div>
        ) : null}
      </Card>
        </div>
        <div className="settings-col">
      <Card title={t("settings.voice")} aside={<RestartBadge />}>
        <Toggle
          checked={Boolean(voice.text_mode)}
          onChange={(next) => patchVoice({ text_mode: next })}
          title={t("settings.textMode")}
          hint={t("settings.textModeHint")}
        />
        <div className="field" style={{ marginTop: 18 }}>
          <span className="field__label">{t("settings.voiceTarget")}</span>
          <div className="segmented">
            {(["asr", "auto", "windows"] as const).map((target) => (
              <button
                key={target}
                className={`segmented__button${
                  (voice.input_target ?? "asr") === target
                    ? " segmented__button--active"
                    : ""
                }`}
                onClick={() => patchVoice({ input_target: target })}
                disabled={!voice.text_mode}
              >
                {target === "asr"
                  ? t("settings.voiceTargetAsr")
                  : target === "auto"
                    ? t("settings.voiceTargetAuto")
                    : t("settings.voiceTargetWindows")}
              </button>
            ))}
          </div>
          <span className="field__hint">{t("settings.voiceTargetHint")}</span>
          <span className="field__hint">{t("settings.voiceSource")}</span>
        </div>
        <div className="field" style={{ marginTop: 18 }}>
          <span className="field__label">{t("settings.voiceChannel")}</span>
          <span className="field__hint">{t("settings.voiceDeviceHint")}</span>
          <div className="segmented">
            {(["remote", "device"] as const).map((source) => (
              <button
                key={source}
                className={`segmented__button${
                  (voice.audio_source ?? "remote") === source
                    ? " segmented__button--active"
                    : ""
                }`}
                onClick={() => patchVoice({ audio_source: source })}
                disabled={!voice.text_mode}
              >
                {source === "remote"
                  ? t("settings.voiceChannelRemote")
                  : t("settings.voiceChannelDevice")}
              </button>
            ))}
          </div>
          {(voice.audio_source ?? "remote") === "device" ? (
            <div className="settings__device">
              <Field label={t("settings.voiceDevice")}>
                <select
                  className="input"
                  value={voice.audio_device ?? ""}
                  onChange={(event) =>
                    patchVoice({ audio_device: event.target.value })
                  }
                >
                  {voiceDevices.length === 0 ? (
                    <option value="">{t("settings.voiceDeviceHint")}</option>
                  ) : null}
                  {voiceDevices.map((device) => (
                    <option key={device.index} value={device.name}>
                      {device.name}
                    </option>
                  ))}
                </select>
              </Field>
              {(voice.audio_device ?? "").toLowerCase().includes("cable") ? (
                <span className="field__hint field__hint--warn">
                  {t("settings.voiceDeviceCableWarning")}
                </span>
              ) : null}
            </div>
          ) : null}
        </div>
        {(voice.input_target ?? "asr") === "asr" ? (
          <details className="details-fold">
            <summary className="details-fold__summary">
              <span>ASR 詳細設定（URL・言語・タイムアウト・長押し）</span>
              <span className="num" style={{ fontSize: 11 }}>
                {voice.asr_language ?? "ja"} · {voice.asr_timeout ?? 30}s
              </span>
            </summary>
            <div className="details-fold__body">
            <div className="row" style={{ marginTop: 14 }}>
              <Field label={t("settings.asrUrl")}>
                <input
                  className="input input--mono"
                  value={voice.asr_url ?? "http://127.0.0.1:9000/asr"}
                  onChange={(event) => patchVoice({ asr_url: event.target.value })}
                />
              </Field>
              <Field label={t("settings.asrLanguage")}>
                <input
                  className="input input--mono"
                  value={voice.asr_language ?? "ja"}
                  onChange={(event) =>
                    patchVoice({ asr_language: event.target.value })
                  }
                />
              </Field>
            </div>
            <div className="row" style={{ marginTop: 14 }}>
              <Field label={t("settings.asrTimeout")}>
                <input
                  className="input input--mono"
                  type="number"
                  step="0.5"
                  value={voice.asr_timeout ?? 30}
                  onChange={(event) =>
                    (() => {
                      if (event.target.value === "") return;
                      patchVoice({ asr_timeout: Number(event.target.value) });
                    })()
                  }
                />
              </Field>
              <Field label={t("settings.minHold")}>
                <input
                  className="input input--mono"
                  type="number"
                  step="100"
                  value={voice.min_hold_ms ?? 1000}
                  onChange={(event) =>
                    (() => {
                      if (event.target.value === "") return;
                      patchVoice({ min_hold_ms: Number(event.target.value) });
                    })()
                  }
                />
              </Field>
              <Field label={t("settings.releaseDebounce")}>
                <input
                  className="input input--mono"
                  type="number"
                  step="50"
                  value={voice.release_debounce_ms ?? 250}
                  onChange={(event) =>
                    patchVoice({
                      release_debounce_ms: Number(event.target.value),
                    })
                  }
                />
              </Field>
            </div>
            </div>
          </details>
        ) : null}
      </Card>

      <Card title={t("settings.glassesStartup")} aside={<RestartBadge />}>
        <div className="setting-row">
          <Toggle
            checked={config.glasses_startup_ble_check !== false}
            onChange={(next) =>
              onConfigChange({ ...config, glasses_startup_ble_check: next })
            }
            title={t("settings.glassesStartupBle")}
            hint={t("settings.glassesStartupBleHint")}
          />
        </div>
        <div className="field setting-row__block">
          <span className="field__label">{t("settings.glassesStartupWifiMode")}</span>
          <div className="segmented" role="group" aria-label={t("settings.glassesStartupWifiMode")}>
            {(["prompt", "auto", "off"] as const).map((mode) => {
              const currentMode = config.glasses_startup_wifi_mode ?? "prompt";
              const label =
                mode === "prompt"
                  ? t("settings.glassesStartupWifiPrompt")
                  : mode === "auto"
                    ? t("settings.glassesStartupWifiAuto")
                    : t("settings.glassesStartupWifiOff");
              return (
                <button
                  key={mode}
                  type="button"
                  data-testid={`startup-wifi-mode-${mode}`}
                  className={`segmented__button${
                    currentMode === mode ? " segmented__button--active" : ""
                  }`}
                  onClick={() =>
                    onConfigChange({ ...config, glasses_startup_wifi_mode: mode })
                  }
                >
                  {label}
                </button>
              );
            })}
          </div>
          <span className="field__hint">
            {(config.glasses_startup_wifi_mode ?? "prompt") === "auto"
              ? t("settings.glassesStartupWifiHintAuto")
              : (config.glasses_startup_wifi_mode ?? "prompt") === "off"
                ? t("settings.glassesStartupWifiHintOff")
                : t("settings.glassesStartupWifiHintPrompt")}
          </span>
        </div>
      </Card>
        </div>
      </div>

      <StickySaveBar
        dirty={dirty}
        busy={busy}
        saveLabel={t("buttons.save")}
        discardLabel={t("common.discard")}
        onSave={save}
        onDiscard={() => onConfigDiscard?.()}
      />
    </div>
  );
}
