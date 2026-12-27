import { useMemo, useState } from "react";
import { api, type KeyBindings, type MappingAction } from "../api/client";
import { useI18n } from "../i18n";
import { Card, Pill } from "../components/Primitives";
import { PresetSwitcher } from "./PresetSwitcher";
import { REMOTE_BUTTONS, RemoteMap } from "../components/RemoteMap";

interface ButtonsSectionProps {
  bindings: KeyBindings;
  onBindingsChange: (bindings: KeyBindings) => void;
  notify: (message: string, tone: "ok" | "error") => void;
  activePreset?: string;
  onPresetChanged?: () => void;
  voiceHotkey?: string;
}

function describe(action: MappingAction | undefined, cycleLabel: string): string {
  if (!action) return "";
  switch (action.type) {
    case "hotkey":
      return (action.keys ?? []).join(" + ").toUpperCase();
    case "key":
      return String(action.key ?? "");
    case "text":
      return String(action.text ?? "");
    case "click":
      return `(${action.x ?? 0}, ${action.y ?? 0})`;
    case "mouse_wheel":
      return Number(action.delta ?? 0) > 0 ? "▲" : "▼";
    case "command":
      return action.label ?? String(action.args?.[0] ?? "");
    case "preset_cycle":
      return cycleLabel;
    default:
      return action.type;
  }
}

export function ButtonsSection({
  bindings,
  onBindingsChange,
  notify,
  activePreset = "",
  onPresetChanged,
  voiceHotkey = "rightalt",
}: ButtonsSectionProps) {
  const { t } = useI18n();
  const [selected, setSelected] = useState("power");
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);

  const assignments = bindings.button_bindings ?? {};
  const current = assignments[selected]?.[0];

  const appPath = useMemo(() => {
    if (!current || current.type !== "command") return "";
    return current.args?.[0] ?? "";
  }, [current]);

  const update = (actions: MappingAction[]) => {
    onBindingsChange({
      ...bindings,
      button_bindings: { ...assignments, [selected]: actions },
    });
    setDirty(true);
  };

  const pickProgram = async () => {
    setBusy(true);
    try {
      const { path } = await api.pickFile();
      if (!path) return;
      update([
        {
          type: "command",
          args: [path],
          cwd: path.replace(/[\\/][^\\/]+$/, ""),
          label: path.split(/[\\/]/).pop() ?? path,
        },
      ]);
      notify(`${t("buttons.app")}: ${path}`, "ok");
    } catch (error) {
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    } finally {
      setBusy(false);
    }
  };

  const test = async () => {
    setBusy(true);
    try {
      const { summary } = await api.testAction(selected);
      notify(`${t("buttons.test")}: ${summary}`, "ok");
    } catch (error) {
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    } finally {
      setBusy(false);
    }
  };

  const save = async () => {
    setBusy(true);
    try {
      await api.saveBindings(bindings);
      setDirty(false);
      notify(t("buttons.saved"), "ok");
    } catch (error) {
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <PresetSwitcher
        active={activePreset}
        onChanged={() => onPresetChanged?.()}
      />
      <div className="grid grid--two">
      <Card title={t("buttons.title")} hint={t("buttons.hint")}>
        <div className="remote">
          <RemoteMap
            selected={selected}
            bindings={assignments}
            onSelect={setSelected}
          />
        </div>
        <div className="remote__legend">
          {REMOTE_BUTTONS.map((button) => (
            <button
              key={button.id}
              className={`remote__chip${
                selected === button.id ? " remote__chip--selected" : ""
              }`}
              onClick={() => setSelected(button.id)}
            >
              {button.label}
            </button>
          ))}
        </div>
      </Card>

      <Card
        title={t("buttons.current")}
        hint={
          REMOTE_BUTTONS.find((button) => button.id === selected)?.usage ?? ""
        }
        aside={
          <Pill tone={current ? "ok" : "idle"}>
            {current ? describe(current, t("preset.cycleAction")) : t("buttons.empty")}
          </Pill>
        }
      >
        <div className="mapping__summary">
          {current ? describe(current, t("preset.cycleAction")) : t("buttons.empty")}
        </div>

        {appPath ? (
          <>
            <p className="field__label" style={{ marginTop: 14 }}>
              {t("buttons.path")}
            </p>
            <div className="mapping__path">{appPath}</div>
          </>
        ) : null}

        <p className="field__label" style={{ marginTop: 16 }}>
          {t("buttons.action")}
        </p>
        <div className="actions">
          <button
            className={`actions__button${
              current?.type === "hotkey" ? " actions__button--active" : ""
            }`}
            onClick={() =>
              update([
                {
                  type: "hotkey",
                  keys: current?.type === "hotkey" ? current.keys ?? [] : ["ctrl"],
                },
              ])
            }
          >
            {t("buttons.hotkey")}
          </button>
          <button
            className={`actions__button${
              current?.type === "click" ? " actions__button--active" : ""
            }`}
            onClick={() =>
              update([
                {
                  type: "click",
                  x: current?.type === "click" ? current.x ?? 0 : 0,
                  y: current?.type === "click" ? current.y ?? 0 : 0,
                  button: "left",
                  label: t("buttons.click"),
                },
              ])
            }
          >
            {t("buttons.click")}
          </button>
          <button
            className={`actions__button${
              current?.type === "command" ? " actions__button--active" : ""
            }`}
            onClick={pickProgram}
            disabled={busy}
          >
            {t("buttons.app")}
          </button>
          <button
            className={`actions__button${
              current?.type === "text" ? " actions__button--active" : ""
            }`}
            onClick={() =>
              update([
                {
                  type: "text",
                  text: current?.type === "text" ? current.text ?? "" : "",
                },
              ])
            }
          >
            {t("buttons.text")}
          </button>
          <button
            className={`actions__button${
              current?.type === "mouse_wheel" ? " actions__button--active" : ""
            }`}
            onClick={() =>
              update([{ type: "mouse_wheel", delta: current?.type === "mouse_wheel" ? current.delta ?? 120 : 120 }])
            }
          >
            {t("buttons.wheel")}
          </button>
          <button
            className={`actions__button${
              current?.type === "hotkey" &&
              (current.keys ?? []).join("+") === voiceHotkey
                ? " actions__button--active"
                : ""
            }`}
            onClick={() =>
              update([
                {
                  type: "hotkey",
                  keys: [voiceHotkey],
                  label: t("buttons.voiceInput"),
                },
              ])
            }
          >
            {t("buttons.voiceInput")}
          </button>
          <button
            className={`actions__button${
              current?.type === "preset_cycle" ? " actions__button--active" : ""
            }`}
            onClick={() =>
              update([{ type: "preset_cycle", label: t("preset.cycleAction") }])
            }
          >
            {t("preset.cycleAction")}
          </button>
          <button
            className="actions__button"
            onClick={() => update([])}
          >
            {t("buttons.clear")}
          </button>
        </div>

        <div className="actions" style={{ marginTop: 18 }}>
          <button className="btn" onClick={test} disabled={busy || !current}>
            {t("buttons.test")}
          </button>
          <button
            className="btn btn--primary"
            onClick={save}
            disabled={busy || !dirty}
          >
            {t("buttons.save")}
          </button>
        </div>
      </Card>
      </div>
    </div>
  );
}
