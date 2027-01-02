import { useCallback, useEffect, useState } from "react";
import {
  api,
  type CustomPreset,
  type PresetProcess,
  type SwitchTargetRow,
} from "../api/client";
import { useI18n } from "../i18n";
import { Card, ConfirmDialog, Pill, PromptDialog, Toggle } from "../components/Primitives";
import {
  IconArrowRight,
  IconEdit,
  IconPlus,
  IconRefresh,
  IconTrash,
  IconX,
} from "../components/Icons";
import { errorWords } from "../components/errorWords";

/**
 * Profile management cockpit.
 *
 * Top deck shows every built-in and custom profile with instant activation,
 * next-switch summary, linked apps, and create/rename/delete controls.
 * Below, a balanced 2-column workspace configures the switch-key transition
 * matrix and automatic foreground-app tracking side by side.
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
  const [deleteAllOpen, setDeleteAllOpen] = useState(false);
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
      notify(errorWords(t, error), "error");
      try {
        await load();
      } catch {
        // ignore reload error after notifying
      }
    } finally {
      setBusy(false);
    }
  };

  const nameOf = (id: string) =>
    names[id] ?? custom.find((item) => item.id === id)?.name ?? id;

  const customById = new Map(custom.map((item) => [item.id, item]));
  const rowByPreset = new Map(rows.map((row) => [row.preset, row]));
  const appsByPreset = new Map<string, string[]>();
  for (const entry of processes) {
    const list = appsByPreset.get(entry.profile) ?? [];
    list.push(entry.process);
    appsByPreset.set(entry.profile, list);
  }

  const activatePreset = (presetId: string) =>
    run(async () => {
      await api.activatePreset(presetId);
      notify(`${t("preset.switched")}: ${nameOf(presetId)}`, "ok");
    });

  const saveTarget = (nextTarget: string, nextLaunch: boolean, preset = "") =>
    run(async () => {
      await api.setSwitchTarget(nextTarget, nextLaunch, preset);
    });

  const changeRow = (preset: string, next: Partial<SwitchTargetRow>) => {
    setRows((current) =>
      current.map((row) => (row.preset === preset ? { ...row, ...next } : row))
    );
  };

  const executeClearKeys = async (preset: string) => {
    setPendingClearPreset(null);
    await run(async () => {
      await api.clearPresetKeys(preset);
      notify(`${t("preset.cleared")}: ${nameOf(preset)}`, "ok");
      await load();
    });
  };

  const saveAsDefaults = () =>
    run(async () => {
      const answer = await api.savePresetsAsDefaults();
      notify(`${t("preset.savedAsDefaults")} (${answer.count})`, "ok");
      await load();
    });

  const executeDeleteAll = () => {
    setDeleteAllOpen(false);
    void run(async () => {
      await api.deleteAllPresets();
      notify(t("preset.deletedAll"), "ok");
    });
  };

  const restoreDefaults = () =>
    run(async () => {
      const answer = await api.restoreDefaultPresets();
      notify(`${t("preset.restoredDefaults")} (${answer.count})`, "ok");
    });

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
      notify(`${t("preset.processAdded")}: ${result.process}`, "ok");
    });

  return (
    <div className="preset-page">
      <Card
        title={t("preset.overviewTitle")}
        hint={`${t("preset.overviewHint")} ${t("preset.customTitle")}: ${custom.length} (${t("preset.customHint")})`}
        aside={
          <div className="preset-toolbar">
            <button
              type="button"
              className="btn btn--primary btn--small inline-icon-text"
              onClick={() => setCreateDialogOpen(true)}
              disabled={busy}
            >
              <IconPlus size={13} />
              <span>{t("preset.create")}</span>
            </button>
            <button
              type="button"
              className="btn btn--small"
              onClick={() => void saveAsDefaults()}
              disabled={busy || presets.length === 0}
              title={t("preset.saveAsDefaultsHint")}
            >
              {t("preset.saveAsDefaults")}
            </button>
            <button
              type="button"
              className="btn btn--danger-outline btn--small inline-icon-text"
              onClick={() => setDeleteAllOpen(true)}
              disabled={busy || presets.length === 0}
              title={t("preset.deleteAll")}
            >
              <IconTrash size={13} />
              <span>{t("preset.deleteAll")}</span>
            </button>
            <button
              type="button"
              className="btn btn--small inline-icon-text"
              onClick={() => void load()}
              disabled={busy}
              title={t("common.retry")}
            >
              <IconRefresh size={13} />
              <span>{t("common.retry")}</span>
            </button>
          </div>
        }
      >
        {presets.length === 0 ? (
          <div className="preset-empty-all">
            <p className="muted" style={{ margin: 0, fontSize: 12.5 }}>
              {t("preset.emptyAll")}
            </p>
            <button
              type="button"
              className="btn btn--small inline-icon-text"
              onClick={() => void restoreDefaults()}
              disabled={busy}
            >
              <IconRefresh size={13} />
              <span>{t("preset.restoreDefaults")}</span>
            </button>
          </div>
        ) : (
        <div className="preset-deck">
          {presets.map((presetId) => {
            const isActive = presetId === active;
            const customItem = customById.get(presetId);
            const row = rowByPreset.get(presetId);
            const linkedApps = appsByPreset.get(presetId) ?? [];
            const nextId = row?.target || presetId;
            return (
              <div
                key={presetId}
                className={`preset-card${isActive ? " preset-card--active" : ""}`}
                data-testid={`preset-card-${presetId}`}
              >
                <div className="preset-card__top">
                  <button
                    type="button"
                    className="preset-card__title-btn"
                    onClick={() => {
                      if (!isActive) void activatePreset(presetId);
                    }}
                    disabled={busy || isActive}
                    title={isActive ? t("preset.active") : t("preset.usePreset")}
                  >
                    <span className="preset-card__name">{nameOf(presetId)}</span>
                  </button>
                  {isActive ? (
                    <Pill tone="ok">{t("preset.active")}</Pill>
                  ) : (
                    <span className={`preset-kind${customItem ? " preset-kind--custom" : ""}`}>
                      {customItem ? t("preset.kindCustom") : t("preset.kindBuiltin")}
                    </span>
                  )}
                </div>

                <div className="preset-card__meta">
                  <span className="preset-card__flow">
                    <span className="muted">{t("preset.targetShort")}</span>
                    <IconArrowRight size={12} />
                    <span className="mono">{nameOf(nextId)}</span>
                  </span>
                  {row?.launch ? (
                    <span className="preset-chip">{t("preset.launchAfterShort")}</span>
                  ) : null}
                </div>

                <div className="preset-card__apps">
                  {linkedApps.length > 0 ? (
                    linkedApps.map((appName) => (
                      <span className="preset-chip preset-chip--app mono" key={appName}>
                        {appName}
                      </span>
                    ))
                  ) : (
                    <span className="preset-card__empty">{t("preset.noLinkedApp")}</span>
                  )}
                </div>

                <div className="preset-card__foot">
                  {!isActive ? (
                    <button
                      type="button"
                      className="btn btn--small"
                      onClick={() => void activatePreset(presetId)}
                      disabled={busy}
                    >
                      {t("preset.usePreset")}
                    </button>
                  ) : (
                    <span className="preset-card__active-note">● {t("preset.active")}</span>
                  )}
                  <div className="preset-card__tools">
                    {customItem ? (
                      <>
                        <button
                          type="button"
                          className="preset__tool"
                          onClick={() => setRenameTarget(customItem)}
                          disabled={busy}
                          title={t("preset.rename")}
                          aria-label={t("preset.rename")}
                        >
                          <IconEdit size={13} />
                        </button>
                        <button
                          type="button"
                          className="preset__tool preset__tool--danger"
                          onClick={() => setPendingDeletePreset(customItem)}
                          disabled={busy}
                          title={t("preset.delete")}
                          aria-label={t("preset.delete")}
                        >
                          <IconX size={13} />
                        </button>
                      </>
                    ) : null}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
        )}
        {presets.length > 0 && custom.length === 0 ? (
          <p className="muted" style={{ margin: "12px 0 0", fontSize: 12 }}>
            {t("preset.noCustom")}
          </p>
        ) : null}
      </Card>

      <div className="preset-workspace">
        <Card
          title={t("preset.detailTitle")}
          hint={t("preset.switchTarget")}
          aside={<Pill tone={active ? "ok" : "idle"}>{nameOf(active)}</Pill>}
        >
          <p className="switchtarget__hint" style={{ marginTop: 0, marginBottom: 12 }}>
            {t("preset.switchTargetHint")} {t("preset.switchTargetPerProfile")}
          </p>
          {rows.length > 0 ? (
            <div className="switchrows">
              {rows.map((row) => (
                <div className="switchrow switchrow--matrix" key={row.preset}>
                  <span className="switchrow__name">{nameOf(row.preset)}</span>
                  <span className="switchrow__arrow" aria-hidden="true">
                    <IconArrowRight size={13} />
                  </span>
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
                        saveTarget(row.target, event.target.checked, row.preset);
                      }}
                      disabled={busy}
                    />
                    <span>{t("preset.launchAfterShort")}</span>
                  </label>
                  <button
                    type="button"
                    className="preset__tool preset__tool--danger"
                    onClick={() => setPendingClearPreset(row.preset)}
                    disabled={busy}
                    title={t("preset.clearKeys")}
                    aria-label={t("preset.clearKeys")}
                  >
                    <IconTrash size={13} />
                  </button>
                </div>
              ))}
            </div>
          ) : (
            <>
              <div className="actions">
                {presets.map((preset) => (
                  <button
                    type="button"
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
            </>
          )}
        </Card>

        <Card title={t("preset.processTitle")} hint={t("preset.processHint")}>
          <div className="preset-follow-bar">
            <Toggle
              checked={follow}
              onChange={(next) => void toggleFollow(next)}
              title={t("preset.followTitle")}
              hint={t("preset.followHint")}
            />
          </div>

          {processes.length > 0 ? (
            <div className="switchrows" style={{ marginTop: 14 }}>
              {processes.map((row) => (
                <div className="switchrow switchrow--process" key={row.process}>
                  <span className="switchrow__name mono">{row.process}</span>
                  <span className="switchrow__arrow" aria-hidden="true">
                    <IconArrowRight size={13} />
                  </span>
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
                    type="button"
                    className="preset__tool preset__tool--danger"
                    onClick={() => void changeProcess(row.process, "")}
                    disabled={busy}
                    title={t("preset.processRemove")}
                    aria-label={t("preset.processRemove")}
                  >
                    <IconX size={13} />
                  </button>
                </div>
              ))}
            </div>
          ) : (
            <p className="muted" style={{ marginTop: 14 }}>
              {t("preset.processEmpty")}
            </p>
          )}

          <div className="process-add">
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
              type="button"
              className="btn btn--small inline-icon-text"
              onClick={() => void addCurrentApp()}
              disabled={busy || !newProfile}
            >
              <IconPlus size={13} />
              <span>{t("preset.addCurrent")}</span>
            </button>
          </div>
        </Card>
      </div>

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
        open={deleteAllOpen}
        title={t("preset.deleteAll")}
        message={t("preset.deleteAllConfirm")}
        confirmLabel={t("preset.deleteAll")}
        danger
        onConfirm={executeDeleteAll}
        onCancel={() => setDeleteAllOpen(false)}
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
    </div>
  );
}
