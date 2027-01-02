import { useCallback, useEffect, useMemo, useState } from "react";
import { api, type KeyBindings, type MappingAction } from "../api/client";
import { useI18n } from "../i18n";
import { Card, Pill, StickySaveBar } from "../components/Primitives";
import { REMOTE_BUTTONS, RemoteMap } from "../components/RemoteMap";
import { describeTokens } from "../components/keyRecorder";
import { useKeyRecorder } from "../components/useKeyRecorder";
import { useApiCall } from "../components/useApiCall";
import { describeAction, describeActionWithPath } from "../components/actionText";
import { errorWords } from "../components/errorWords";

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
  const { busy, run } = useApiCall(notify);
  const [capturing, setCapturing] = useState(false);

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
      notify(errorWords(t, error), "error");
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
    // The place moved, so the window of the old place is not the
    // window of the new one.
    let window = { window_class: "", window_title: "", window_process: "" };
    try {
      window = await api.screenWindow(Math.round(x), Math.round(y));
    } catch {
      // The window is a help, so the place is written without it.
    }
    const next = {
      ...action,
      x: Math.round(x),
      y: Math.round(y),
      label: `(${Math.round(x)}, ${Math.round(y)})`,
      target_x: Math.round(x),
      target_y: Math.round(y),
      target_class: window.window_class ?? "",
      target_title: window.window_title ?? "",
      target_process: window.window_process ?? "",
    };
    // The place belongs to the key of the row, not to the key that is
    // picked in the drawing, so the row itself is written.
    const buttonBindings = { ...assignments, [row.id]: [next] };
    onBindingsChange({ ...bindings, button_bindings: buttonBindings });
    try {
      await api.saveBindings({ ...bindings, button_bindings: buttonBindings });
      setDirty(false);
      // 打った文字の下書きを捨てる。残すと、欄が古い数字を
      // 見せたままになる（±1 で動かしても 100 のまま）。
      setPointTexts((current) => {
        const next = { ...current };
        delete next[pointKey(row, "x")];
        delete next[pointKey(row, "y")];
        return next;
      });
    } catch (error) {
      notify(errorWords(t, error), "error");
    }
  };

  /**
   * Look up the window of the clicks that have no window yet.
   *
   * The click goes to the window that is in front, so the window of the
   * place has to be known.  The clicks that were saved before this was
   * thought of are repaired here, so the user does not have to capture
   * them one by one again.
   */
  const repairTheWindows = async () => {
    await run(async () => {
      const buttonBindings: Record<string, MappingAction[]> = {
        ...assignments,
      };
      let repaired = 0;
      for (const [button, actions] of Object.entries(assignments)) {
        const action = actions[0];
        if (!action || action.type !== "click") continue;
        if (action.target_class) continue;
        if (typeof action.x !== "number" || typeof action.y !== "number") continue;
        try {
          const window = await api.screenWindow(action.x, action.y);
          buttonBindings[button] = [
            {
              ...action,
              target_x: action.x,
              target_y: action.y,
              target_class: window.window_class ?? "",
              target_title: window.window_title ?? "",
              target_process: window.window_process ?? "",
            },
          ];
          repaired += 1;
        } catch (error) {
          notify(errorWords(t, error), "error");
        }
      }
      if (repaired === 0) {
        notify(t("buttons.clickWindowsNone"), "ok");
        return;
      }
      onBindingsChange({ ...bindings, button_bindings: buttonBindings });
      try {
        await api.saveBindings({ ...bindings, button_bindings: buttonBindings });
        setDirty(false);
        notify(`${t("buttons.clickWindowsDone")}: ${repaired}`, "ok");
      } catch (error) {
        notify(errorWords(t, error), "error");
      }
    });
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
  const recordTokens = useCallback(
    (tokens: string[]) => {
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

  useKeyRecorder({
    recording: capturing,
    onTokens: recordTokens,
    onCancel: () => setCapturing(false),
  });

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
    await run(async () => {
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
    });
  };

  const test = async () => {
    await run(async () => {
      const answer = await api.testAction(selected);
      // The words are made here, so they are in the language of the
      // user.  The answer of the server is only the last resort.
      const words = describeActionWithPath(
        answer.action,
        answer.path ?? "",
        t("preset.cycleAction"),
        cycleTarget
      );
      notify(`${t("buttons.test")}: ${words || answer.summary}`, "ok");
    });
  };

  // The actions that send keys or text can have a place.  The place is
  // clicked first, so the keys arrive at the window that is there.
  const canHaveTarget =
    current?.type === "hotkey" || current?.type === "text";

  const setTarget = (
    x: number | undefined,
    y: number | undefined,
    windowClass = "",
    windowTitle = ""
  ) => {
    if (!current) return;
    const next = { ...current };
    if (x === undefined && y === undefined) {
      delete next.target_x;
      delete next.target_y;
      delete next.target_class;
      delete next.target_title;
    } else {
      if (x !== undefined) next.target_x = x;
      if (y !== undefined) next.target_y = y;
      // The window of the place is kept, so the keys can go there even
      // when another window is in front.
      next.target_class = windowClass;
      next.target_title = windowTitle;
    }
    update([next]);
  };

  const captureTarget = async () => {
    notify(t("buttons.clickWaiting"), "ok");
    try {
      const point = await api.captureScreenPoint(10, t("buttons.clickInstruction"));
      if (!point.captured) {
        notify(t("buttons.clickTimeout"), "error");
        return;
      }
      setTarget(
        point.x,
        point.y,
        point.window_class ?? "",
        point.window_title ?? ""
      );
      notify(`${t("buttons.targetSet")}: ${point.x}, ${point.y}`, "ok");
    } catch (error) {
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    }
  };

  const captureClickPoint = async () => {
    notify(t("buttons.clickWaiting"), "ok");
    await run(async () => {
        const point = await api.captureScreenPoint(10, t("buttons.clickInstruction"));
        if (!point.captured) {
          notify(`${t("buttons.clickTimeout")} (${point.x}, ${point.y})`, "error");
          return;
        }
        update([
          {
            type: "click",
            x: point.x,
            y: point.y,
            // screen_capture.py uses right-click only as the coordinate picker so
            // it doesn't collide with clicking the UI button; the remote action
            // itself should default to a normal LEFT click (adjustable via dropdown).
            button: "left",
            label: t("buttons.click"),
            // The click goes to the window that is in front.  So the
            // window of the place is remembered, and it is brought to
            // the front before the click.
            target_x: point.x,
            target_y: point.y,
            target_class: point.window_class ?? "",
            target_title: point.window_title ?? "",
            target_process: point.window_process ?? "",
          },
        ]);
        notify(`${t("buttons.clickCaptured")} (${point.x}, ${point.y})`, "ok");
    });
  };

  const restartBridge = async () => {
    await run(async () => {
      const result = await api.restartBridge();
      notify(`${t("buttons.restarted")} · pid ${result.pid}`, "ok");
    });
  };

  const save = async () => {
    await run(async () => {
      await api.saveBindings(bindings);
      setDirty(false);
      notify(t("buttons.saved"), "ok");
    });
  };

  const discardChanges = async () => {
    try {
      const fresh = await api.state();
      onBindingsChange(fresh.bindings ?? {});
      setDirty(false);
      setPointTexts({});
    } catch (error) {
      notify(errorWords(t, error), "error");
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
            <p className="field__label" style={{ marginTop: 9 }}>
              {t("buttons.path")}
            </p>
            <div className="mapping__path">{appPath}</div>
          </>
        ) : null}

        {current?.type === "preset_cycle" ? (
          <div className="mapping__note">{t("preset.switchNote")}</div>
        ) : null}

        <p className="field__label" style={{ marginTop: 10 }}>
          {t("buttons.action")}
        </p>
        <div className="action-groups">
          <div className="action-group">
            <span className="action-group__label">入力</span>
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
          {current?.type === "click" ? (
            <select
              aria-label="click-button"
              value={String(current.button ?? "left").toLowerCase() === "right" ? "right" : "left"}
              onChange={(event) =>
                update([
                  {
                    ...current,
                    button: event.target.value === "right" ? "right" : "left",
                  },
                ])
              }
              disabled={busy}
              className="actions__button"
            >
              <option value="left">左クリック</option>
              <option value="right">右クリック</option>
            </select>
          ) : null}
          <button
            className="actions__button"
            onClick={() => void repairTheWindows()}
            disabled={busy}
            title={t("buttons.clickWindowsHint")}
          >
            {t("buttons.clickWindows")}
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
          </div>
          <div className="action-group">
            <span className="action-group__label">アプリ</span>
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
          </div>
          <div className="action-group">
            <span className="action-group__label">連携</span>
          <button
            className={`actions__button${
              current?.type === "glass_live_toggle" ? " actions__button--active" : ""
            }`}
            onClick={() =>
              update([
                {
                  type: "glass_live_toggle",
                  mode:
                    current?.type === "glass_live_toggle"
                      ? String(current.mode ?? "toggle")
                      : "toggle",
                  label: t("buttons.glassLive"),
                },
              ])
            }
          >
            {t("buttons.glassLive")}
          </button>
          {current?.type === "glass_live_toggle" ? (
            <select
              aria-label="glass-live-mode"
              value={String(current.mode ?? "toggle")}
              onChange={(event) =>
                update([
                  {
                    ...current,
                    mode: event.target.value,
                    label: t("buttons.glassLive"),
                  },
                ])
              }
              disabled={busy}
              className="actions__button"
            >
              <option value="toggle">{t("buttons.glassLiveModeToggle")}</option>
              <option value="start">{t("buttons.glassLiveModeStart")}</option>
              <option value="stop">{t("buttons.glassLiveModeStop")}</option>
              <option value="wakeup_toggle">{t("buttons.glassLiveModeWakeup")}</option>
            </select>
          ) : null}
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
        </div>

        {canHaveTarget ? (
          <div className="target">
            <p className="field__label">{t("buttons.target")}</p>
            <p className="muted" style={{ marginBottom: 8 }}>
              {t("buttons.targetHint")}
            </p>
            <div className="target__row">
              <input
                className="input input--mono target__input"
                type="number"
                aria-label={t("buttons.targetX")}
                value={
                  current?.target_x === undefined
                    ? ""
                    : String(current.target_x)
                }
                onChange={(event) => {
                  // 空欄を 0 にしない（0 が保存されてしまう）。
                  if (event.target.value === "") return;
                  setTarget(Number(event.target.value), current?.target_y);
                }}
              />
              <input
                className="input input--mono target__input"
                type="number"
                aria-label={t("buttons.targetY")}
                value={
                  current?.target_y === undefined
                    ? ""
                    : String(current.target_y)
                }
                onChange={(event) => {
                  if (event.target.value === "") return;
                  setTarget(current?.target_x, Number(event.target.value));
                }}
              />
              <button
                className="btn btn--small"
                onClick={() => void captureTarget()}
                disabled={busy}
              >
                {t("buttons.targetCapture")}
              </button>
              {current?.target_x === undefined ? null : (
                <button
                  className="btn btn--small"
                  onClick={() => setTarget(undefined, undefined, "", "")}
                  disabled={busy}
                >
                  {t("buttons.targetClear")}
                </button>
              )}
            </div>
          </div>
        ) : null}

        <div className="actions" style={{ marginTop: 18 }}>
          <button className="btn" onClick={test} disabled={busy || !current}>
            {t("buttons.test")}
          </button>
          <button
            className={`btn${dirty ? " btn--primary" : ""}`}
            onClick={save}
            disabled={busy || !dirty}
          >
            {t("buttons.save")}
          </button>
          <button
            className="btn btn--danger-outline"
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
      <StickySaveBar
        dirty={dirty}
        busy={busy}
        saveLabel={t("buttons.save")}
        discardLabel={t("common.discard")}
        onSave={() => void save()}
        onDiscard={() => void discardChanges()}
      />
    </div>
  );
}
