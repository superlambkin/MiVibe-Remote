import { useCallback, useEffect, useState } from "react";
import {
  api,
  type CustomPreset,
  type PresetProcess,
  type SwitchTargetRow,
} from "../api/client";
import { useI18n } from "../i18n";
import { Card, ConfirmDialog, Pill, PromptDialog, Toggle } from "../components/Primitives";
import { IconEdit, IconX } from "../components/Icons";
import { errorWords } from "../components/errorWords";

/**
 * The details of the profiles.
 *
 * Every profile keeps the profile that the switch key activates and
 * whether the application is started after it.  The profiles of the user
 * are created, renamed and removed here.
 */
export function PresetSection({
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
  const [target, setTarget] = useState("");
  const [launch, setLaunch] = useState(false);
  const [rows, setRows] = useState<SwitchTargetRow[]>([]);
  const [processes, setProcesses] = useState<PresetProcess[]>([]);
  const [follow, setFollow] = useState(false);
  const [newProfile, setNewProfile] = useState("");
  const [busy, setBusy] = useState(false);
  const [pendingClearPreset, setPendingClearPreset] = useState<string | null>(null);
  const [pendingDeletePreset, setPendingDeletePreset] = useState<CustomPreset | null>(null);
  const [createDialogOpen, setCreateDialogOpen] = useState(false);
  const [renameTarget, setRenameTarget] = useState<CustomPreset | null>(null);

  const load = useCallback(async () => {
    try {
      const info = await api.presets();
      setPresets(info.presets);
      setCustom(info.custom ?? []);
      setNames(info.names ?? {});
      const setting = await api.switchTarget();
      setTarget(setting.target);
      setLaunch(setting.launch);
      setRows(setting.presets ?? []);
      const mapping = await api.presetProcesses();
      setProcesses(mapping.processes ?? []);
      setFollow(Boolean(mapping.follow));
    } catch (error) {
      notify(errorWords(t, error), "error");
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
      notify(errorWords(t, error), "error");
      // 楽観的に変えた行を、サーバーの値に戻す。戻さないと、
      // 断られた値がそのまま画面に残る。
      try {
        await load();
      } catch {
        // 読み直しが失敗しても、知らせるべきことはもう知らせた。
      }
    } finally {
      setBusy(false);
    }
  };

  const saveTarget = (nextTarget: string, nextLaunch: boolean, preset = "") =>
    run(async () => {
      await api.setSwitchTarget(nextTarget, nextLaunch, preset);
    });

  // The row changes right away, so the answer of the server does not have
  // to arrive before the choice is visible.
  const changeRow = (preset: string, next: Partial<SwitchTargetRow>) => {
    setRows((current) =>
      current.map((row) => (row.preset === preset ? { ...row, ...next } : row))
    );
  };

  // The keys that are saved for a profile can be cleared, so the
  // profile starts over without a key.
  const clearKeys = (preset: string) => {
    setPendingClearPreset(preset);
  };

  const executeClearKeys = async (preset: string) => {
    setPendingClearPreset(null);
    await run(async () => {
      await api.clearPresetKeys(preset);
      notify(`${t("preset.cleared")}: ${nameOf(preset)}`, "ok");
      await load();
    });
  };

  // The profiles that are in use now are kept as the ones that every
  // new profile starts from.
  const saveAsDefaults = () =>
    run(async () => {
      const answer = await api.savePresetsAsDefaults();
      notify(
        `${t("preset.savedAsDefaults")} (${answer.count})`,
        "ok"
      );
      await load();
    });

  const remove = (preset: CustomPreset) => {
    setPendingDeletePreset(preset);
  };

  const create = () => {
    setCreateDialogOpen(true);
  };

  const rename = (preset: CustomPreset) => {
    setRenameTarget(preset);
  };

  // The name of a profile: the factory knows its own, and the user can
  // name the profiles of their own.
  const nameOf = (id: string) =>
    names[id] ?? custom.find((item) => item.id === id)?.name ?? id;

  const toggleFollow = (enabled: boolean) =>
    run(async () => {
      const result = await api.setFollowForeground(enabled);
      setFollow(Boolean(result.enabled));
      setProcesses(result.processes ?? []);
    });

  const changeProcess = (process: string, profile: string) =>
    run(async () => {
      const result = await api.setPresetProcess(process, profile);
      setProcesses(result.processes ?? []);
    });

  const addCurrentApp = () =>
    run(async () => {
      const result = await api.addForegroundProcess(newProfile);
      setProcesses(result.processes ?? []);
      notify(
        `${t("preset.processAdded")}: ${result.process}`,
        "ok"
      );
    });

  return (
    <>
      <Card
        title={t("preset.detailTitle")}
        hint={t("preset.detailHint")}
        aside={<Pill tone={active ? "ok" : "idle"}>{nameOf(active)}</Pill>}
      >
        <div className="switchtarget">
          <div className="switchtarget__head">
            <span className="field__label">{t("preset.switchTarget")}</span>
            <span className="switchtarget__hint">
              {t("preset.switchTargetHint")} {t("preset.switchTargetPerProfile")}
            </span>
          </div>
          {rows.length > 0 ? (
            <div className="switchrows">
              {rows.map((row) => (
                <div className="switchrow" key={row.preset}>
                  <span className="switchrow__name">{nameOf(row.preset)}</span>
                  <select
                    className="input input--mono switchrow__select"
                    value={row.target || row.preset}
                    onChange={(event) => {
                      changeRow(row.preset, { target: event.target.value });
                      saveTarget(event.target.value, row.launch, row.preset);
                    }}
                    disabled={busy}
                  >
                    {presets.map((preset) => (
                      <option key={preset} value={preset}>
                        {nameOf(preset)}
                      </option>
                    ))}
                  </select>
                  <label className="switchrow__launch">
                    <input
                      type="checkbox"
                      checked={row.launch}
                      onChange={(event) => {
                        changeRow(row.preset, { launch: event.target.checked });
                        saveTarget(
                          row.target,
                          event.target.checked,
                          row.preset
                        );
                      }}
                      disabled={busy}
                    />
                    <span>{t("preset.launchAfterShort")}</span>
                  </label>
                  <button
                    className="preset__tool"
                    onClick={() => clearKeys(row.preset)}
                    disabled={busy}
                    title={t("preset.clearKeys")}
                  >
                    ⌫
                  </button>
                </div>
              ))}
            </div>
          ) : (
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
          )}
          {rows.length === 0 ? (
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
          ) : null}
        </div>
      </Card>

      <Card title={t("preset.followTitle")} hint={t("preset.followHint")}>
        <Toggle
          checked={follow}
          onChange={(next) => void toggleFollow(next)}
          title={t("preset.followTitle")}
          hint={t("preset.followHint")}
        />
      </Card>

      <Card title={t("preset.processTitle")} hint={t("preset.processHint")}>
        {processes.length > 0 ? (
          <div className="switchrows">
            {processes.map((row) => (
              <div className="switchrow" key={row.process}>
                <span className="switchrow__name">{row.process}</span>
                <select
                  className="input input--mono switchrow__select"
                  value={row.profile}
                  onChange={(event) =>
                    void changeProcess(row.process, event.target.value)
                  }
                  disabled={busy}
                >
                  {presets.map((preset) => (
                    <option key={preset} value={preset}>
                      {nameOf(preset)}
                    </option>
                  ))}
                </select>
                <button
                  className="preset__tool"
                  onClick={() => void changeProcess(row.process, "")}
                  disabled={busy}
                  title={t("preset.processRemove")}
                >
                  <IconX size={13} />
                </button>
              </div>
            ))}
          </div>
        ) : (
          <p className="muted">{t("preset.processEmpty")}</p>
        )}
        <div className="actions" style={{ marginTop: 14 }}>
          <select
            className="input input--mono switchrow__select"
            value={newProfile}
            onChange={(event) => setNewProfile(event.target.value)}
            disabled={busy || presets.length === 0}
          >
            <option value="">{t("preset.processChoose")}</option>
            {presets.map((preset) => (
              <option key={preset} value={preset}>
                {nameOf(preset)}
              </option>
            ))}
          </select>
          <button
            className="btn btn--small"
            onClick={() => void addCurrentApp()}
            disabled={busy || !newProfile}
          >
            {t("preset.addCurrent")}
          </button>
        </div>
      </Card>

      <Card title={t("preset.customTitle")} hint={t("preset.customHint")}>
        <div className="actions">
          {custom.length > 0 ? (
            custom.map((preset) => (
              <span className="preset__entry" key={preset.id}>
                <span className="preset__name">{preset.name}</span>
                <button
                  className="preset__tool"
                  onClick={() => rename(preset)}
                  disabled={busy}
                  title={t("preset.rename")}
                >
                  <IconEdit size={13} />
                </button>
                <button
                  className="preset__tool"
                  onClick={() => remove(preset)}
                  disabled={busy}
                  title={t("preset.delete")}
                >
                  <IconX size={13} />
                </button>
              </span>
            ))
          ) : (
            <span className="muted">{t("preset.noCustom")}</span>
          )}
          <button className="btn btn--small" onClick={create} disabled={busy}>
            {t("preset.create")}
          </button>
          <button
            className="btn btn--small"
            onClick={() => void saveAsDefaults()}
            disabled={busy}
            title={t("preset.saveAsDefaultsHint")}
          >
            {t("preset.saveAsDefaults")}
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
      <ConfirmDialog
        open={pendingClearPreset !== null}
        title={t("preset.clearKeys")}
        message={
          pendingClearPreset
            ? t("preset.clearKeysConfirm").replace("{name}", nameOf(pendingClearPreset))
            : ""
        }
        confirmLabel={t("preset.clearKeys")}
        danger
        onConfirm={() => {
          if (pendingClearPreset) void executeClearKeys(pendingClearPreset);
        }}
        onCancel={() => setPendingClearPreset(null)}
      />
      <ConfirmDialog
        open={pendingDeletePreset !== null}
        title={t("preset.delete")}
        message={t("preset.deleteConfirm")}
        confirmLabel={t("preset.delete")}
        danger
        onConfirm={() => {
          const targetPreset = pendingDeletePreset;
          setPendingDeletePreset(null);
          if (targetPreset) {
            void run(async () => {
              await api.deletePreset(targetPreset.id);
            });
          }
        }}
        onCancel={() => setPendingDeletePreset(null)}
      />
      <PromptDialog
        open={createDialogOpen}
        title={t("preset.newName")}
        initialValue={t("preset.newName")}
        confirmLabel={t("preset.create")}
        onSubmit={(name) => {
          setCreateDialogOpen(false);
          void run(async () => {
            await api.createPreset(name);
          });
        }}
        onCancel={() => setCreateDialogOpen(false)}
      />
      <PromptDialog
        open={renameTarget !== null}
        title={t("preset.rename")}
        initialValue={renameTarget?.name ?? ""}
        confirmLabel={t("buttons.save")}
        onSubmit={(name) => {
          const targetPreset = renameTarget;
          setRenameTarget(null);
          if (targetPreset) {
            void run(async () => {
              await api.renamePreset(targetPreset.id, name);
            });
          }
        }}
        onCancel={() => setRenameTarget(null)}
      />
    </>
  );
}
