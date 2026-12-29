import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, type KeyBindings, type MappingAction } from "../api/client";
import { useI18n } from "../i18n";
import { Card, Pill } from "../components/Primitives";
import { REMOTE_BUTTONS, RemoteMap } from "../components/RemoteMap";
import {
  MODIFIER_CODES,
  describeTokens,
  keyTokensFromCode,
} from "../components/keyRecorder";
import { describeAction } from "../components/actionText";

interface ButtonsSectionProps {
  bindings: KeyBindings;
  onBindingsChange: (bindings: KeyBindings) => void;
  onDirtyChange?: (dirty: boolean) => void;
  notify: (message: string, tone: "ok" | "error") => void;
  voiceHotkey?: string;
  /** The profile that a key with the cycle action switches to now. */
  cycleTarget?: string;
  /** The settings of the voice input, for the row of the microphone. */
  voice?: {
    text_mode?: boolean;
    input_target?: string;
  };
}

/** The words of one action.  They live in one place, so the history of the received keys says the same. */
function describe(
  action: MappingAction | undefined,
  cycleLabel: string,
  cycleTarget = ""
): string {
  return describeAction(action, cycleLabel, cycleTarget);
}

export function ButtonsSection({
  bindings,
  onBindingsChange,
  onDirtyChange,
  notify,
  voiceHotkey = "rightalt",
  cycleTarget = "",
  voice,
}: ButtonsSectionProps) {
  const { t } = useI18n();
  const [selected, setSelected] = useState("power");
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [capturing, setCapturing] = useState(false);
  // The modifiers are remembered while they are held, so the left and the
  // right side of the keyboard stay apart.
  const heldModifiers = useRef<string[]>([]);

  const assignments = bindings.button_bindings ?? {};
  const current = assignments[selected]?.[0];

  // What the microphone does when it is pressed.
  const voiceAction = useMemo(() => {
    if (!voice?.text_mode) return t("buttons.voiceActionOff");
    if ((voice.input_target ?? "asr") === "windows") {
      return t("buttons.voiceActionWindows");
    }
    return t("buttons.voiceActionAsr");
  }, [voice?.text_mode, voice?.input_target, t]);

  // What is stored right now, so the user can see the saved mapping.
  const savedRows = useMemo(
    () =>
      REMOTE_BUTTONS.map((button) => {
        const action = assignments[button.id]?.[0];
        if (button.id === "mic") {
          // The microphone starts the voice input, not a shortcut of its own.
          return {
            id: button.id,
            label: button.label,
            action: voiceAction,
            point: null as { x: number; y: number } | null,
          };
        }
        return {
          id: button.id,
          label: button.label,
          action: action
            ? describe(action, t("preset.cycleAction"), cycleTarget)
            : "",
          point:
            action && action.type === "click"
              ? { x: Number(action.x ?? 0), y: Number(action.y ?? 0) }
              : null,
        };
      }).filter((row) => row.action !== ""),
    [assignments, cycleTarget, voiceAction, t]
  );

  // Choosing a saved mapping shows the key in the drawing and the point of
  // a click on the screen.
  const chooseSaved = async (row: { id: string; point: { x: number; y: number } | null }) => {
    setSelected(row.id);
    if (!row.point) return;
    try {
      await api.showMarker(row.point.x, row.point.y);
      notify(
        `${t("buttons.markerShown")}: ${row.point.x}, ${row.point.y}`,
        "ok"
      );
    } catch (error) {
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    }
  };

  /**
   * Move the place of a saved click by hand.
   *
   * The record of the screen is coarse, so the place is written with a
   * number and moved with the small buttons.
   */
  // The number that is being typed is kept aside, so the place is
  // written when the user is done with it.
  const [pointTexts, setPointTexts] = useState<Record<string, string>>({});

  const pointKey = (row: { id: string }, axis: "x" | "y") =>
    `${row.id}:${axis}`;

  const movePoint = async (
    row: { id: string },
    x: number,
    y: number
  ) => {
    const actions = assignments[row.id] ?? [];
    const action = actions[0];
    if (!action || action.type !== "click") return;
    const next = {
      ...action,
      x: Math.round(x),
      y: Math.round(y),
      label: `(${Math.round(x)}, ${Math.round(y)})`,
    };
    // The place belongs to the key of the row, not to the key that is
    // picked in the drawing, so the row itself is written.
    const buttonBindings = { ...assignments, [row.id]: [next] };
    onBindingsChange({ ...bindings, button_bindings: buttonBindings });
    try {
      await api.saveBindings({ ...bindings, button_bindings: buttonBindings });
      setDirty(false);
    } catch (error) {
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    }
  };

  const update = useCallback(
    (actions: MappingAction[]) => {
      onBindingsChange({
        ...bindings,
        button_bindings: { ...assignments, [selected]: actions },
      });
      setDirty(true);
    },
    [bindings, assignments, selected, onBindingsChange]
  );

  // While recording, the next key press of the physical keyboard becomes
  // the shortcut of the selected button.
  const recordShortcut = useCallback(
    (event: KeyboardEvent) => {
      event.preventDefault();
      event.stopPropagation();
      const held = heldModifiers.current;
      if (MODIFIER_CODES.includes(event.code)) {
        if (!held.includes(event.code)) held.push(event.code);
        return;
      }
      const tokens = keyTokensFromCode([...held, event.code]);
      held.length = 0;
      if (tokens.length === 0) return;
      update([
        {
          type: "hotkey",
          keys: tokens,
          label: describeTokens(tokens),
        },
      ]);
      setCapturing(false);
    },
    [update]
  );

  const releaseModifier = useCallback((event: KeyboardEvent) => {
    const held = heldModifiers.current;
    const index = held.indexOf(event.code);
    if (index >= 0) held.splice(index, 1);
  }, []);

  useEffect(() => {
    if (!capturing) return;
    window.addEventListener("keydown", recordShortcut, true);
    window.addEventListener("keyup", releaseModifier, true);
    return () => {
      window.removeEventListener("keydown", recordShortcut, true);
      window.removeEventListener("keyup", releaseModifier, true);
    };
  }, [capturing, recordShortcut, releaseModifier]);

  // The window tells whether a mapping is being edited, so the poll of the
  // saved state does not throw the edit away.
  useEffect(() => {
    onDirtyChange?.(dirty);
  }, [dirty, onDirtyChange]);

  const appPath = useMemo(() => {
    if (!current || current.type !== "command") return "";
    return current.args?.[0] ?? "";
  }, [current]);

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

  const captureClickPoint = async () => {
    setBusy(true);
    notify(t("buttons.clickWaiting"), "ok");
    try {
      const point = await api.captureScreenPoint(10);
      update([
        {
          type: "click",
          x: point.x,
          y: point.y,
          button: point.button === "left" ? "left" : "right",
          label: t("buttons.click"),
        },
      ]);
      notify(
        point.captured
          ? `${t("buttons.clickCaptured")} (${point.x}, ${point.y})`
          : `${t("buttons.clickTimeout")} (${point.x}, ${point.y})`,
        point.captured ? "ok" : "error"
      );
    } catch (error) {
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    } finally {
      setBusy(false);
    }
  };

  const restartBridge = async () => {
    setBusy(true);
    try {
      const result = await api.restartBridge();
      notify(`${t("buttons.restarted")} · pid ${result.pid}`, "ok");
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
            {current ? describe(current, t("preset.cycleAction"), cycleTarget) : t("buttons.empty")}
          </Pill>
        }
      >
        <div className="mapping__summary">
          {current ? describe(current, t("preset.cycleAction"), cycleTarget) : t("buttons.empty")}
        </div>

        {appPath ? (
          <>
            <p className="field__label" style={{ marginTop: 14 }}>
              {t("buttons.path")}
            </p>
            <div className="mapping__path">{appPath}</div>
          </>
        ) : null}

        {current?.type === "preset_cycle" ? (
          <div className="mapping__note">{t("preset.switchNote")}</div>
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
              capturing ? " actions__button--active" : ""
            }`}
            onClick={() => setCapturing((value) => !value)}
          >
            {capturing ? t("buttons.recording") : t("buttons.record")}
          </button>
          <button
            className={`actions__button${
              current?.type === "click" ? " actions__button--active" : ""
            }`}
            onClick={captureClickPoint}
            disabled={busy}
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
            onClick={() => update([])}
            title={t("preset.cycleClearHint")}
          >
            {t("preset.cycleAction")}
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
          <button
            className="btn btn--primary"
            onClick={() => update([])}
            disabled={busy || !current}
          >
            {t("buttons.clear")}
          </button>
          <button className="btn" onClick={restartBridge} disabled={busy}>
            {t("buttons.restartBridge")}
          </button>
        </div>

        <div className="savedlist">
          <p className="field__label">{t("buttons.savedList")}</p>
          {savedRows.length > 0 ? (
            <div className="savedlist__rows">
              {savedRows.map((row) => (
                <div
                  className="savedlist__row"
                  key={row.id}
                >
                  <button
                    type="button"
                    className="savedlist__pick"
                    onClick={() => void chooseSaved(row)}
                    title={t("buttons.savedListHint")}
                  >
                    <span className="savedlist__button">{row.label}</span>
                    <span className="savedlist__action mono">{row.action}</span>
                  </button>
                  {row.point ? (
                    <span className="savedlist__point">
                      <input
                        type="number"
                        aria-label={`${row.label} x`}
                        value={
                          pointTexts[pointKey(row, "x")] ??
                          String(Number(row.point?.x ?? 0))
                        }
                        onChange={(event) =>
                          setPointTexts((current) => ({
                            ...current,
                            [pointKey(row, "x")]: event.target.value,
                          }))
                        }
                        onBlur={(event) => {
                          const text = event.target.value.trim();
                          // An empty field is not a place, so it is left
                          // as it was.
                          if (text === "") {
                            setPointTexts((current) => {
                              const next = { ...current };
                              delete next[pointKey(row, "x")];
                              return next;
                            });
                            return;
                          }
                          void movePoint(
                            row,
                            Number(text),
                            row.point?.y ?? 0
                          );
                        }}
                      />
                      <input
                        type="number"
                        aria-label={`${row.label} y`}
                        value={
                          pointTexts[pointKey(row, "y")] ??
                          String(Number(row.point?.y ?? 0))
                        }
                        onChange={(event) =>
                          setPointTexts((current) => ({
                            ...current,
                            [pointKey(row, "y")]: event.target.value,
                          }))
                        }
                        onBlur={(event) => {
                          const text = event.target.value.trim();
                          if (text === "") {
                            setPointTexts((current) => {
                              const next = { ...current };
                              delete next[pointKey(row, "y")];
                              return next;
                            });
                            return;
                          }
                          void movePoint(
                            row,
                            row.point?.x ?? 0,
                            Number(text)
                          );
                        }}
                      />
                      <button
                        type="button"
                        className="stepper"
                        onClick={() =>
                          void movePoint(
                            row,
                            (row.point?.x ?? 0) - 1,
                            row.point?.y ?? 0
                          )
                        }
                      >
                        −1
                      </button>
                      <button
                        type="button"
                        className="stepper"
                        onClick={() =>
                          void movePoint(
                            row,
                            (row.point?.x ?? 0) + 1,
                            row.point?.y ?? 0
                          )
                        }
                      >
                        +1
                      </button>
                      <button
                        type="button"
                        className="stepper"
                        onClick={() =>
                          void movePoint(
                            row,
                            row.point?.x ?? 0,
                            (row.point?.y ?? 0) - 1
                          )
                        }
                      >
                        −1
                      </button>
                      <button
                        type="button"
                        className="stepper"
                        onClick={() =>
                          void movePoint(
                            row,
                            row.point?.x ?? 0,
                            (row.point?.y ?? 0) + 1
                          )
                        }
                      >
                        +1
                      </button>
                    </span>
                  ) : null}
                </div>
              ))}
            </div>
          ) : (
            <p className="muted">{t("buttons.savedEmpty")}</p>
          )}
        </div>
      </Card>
      </div>
    </div>
  );
}
