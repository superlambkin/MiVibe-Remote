import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import {
  api,
  type GlassCapture,
  type GlassConfig,
  type GlassFieldSpec,
  type GlassSchema,
  type WifiStatus,
} from "../api/client";
import { useI18n } from "../i18n";
import { Card, ConfirmDialog, Pill, Toggle } from "../components/Primitives";
import { IconCamera, IconRefresh, IconSpark, IconX, IconZap } from "../components/Icons";
import {
  checkGlassHotkey,
  toGlassHotkey,
  type GlassHotkey,
} from "../glassHotkey";
import { useKeyRecorder } from "../components/useKeyRecorder";
import { useApiCall } from "../components/useApiCall";
import { errorWords } from "../components/errorWords";

type GlassValue = string | number | boolean | string[] | undefined;

/**
 * The AI glasses of POC_028.
 *
 * The glasses keep their own settings, so this screen reads them and
 * writes them back.  The shape of the settings comes from the glasses,
 * so every setting is drawn the way the glasses describe it.  The
 * pictures they took are shown here as well.
 */
export function GlassSection({
  notify,
}: {
  notify: (message: string, tone: "ok" | "error") => void;
}) {
  const { t, language } = useI18n();
  const [config, setConfig] = useState<GlassConfig>({});
  // 最新の設定。連続で保存しても、前の変更を消さないため。
  const configRef = useRef<GlassConfig>({});
  useEffect(() => {
    configRef.current = config;
  }, [config]);
  const [captures, setCaptures] = useState<GlassCapture[]>([]);
  const [capturesDir, setCapturesDir] = useState("");
  const [available, setAvailable] = useState(false);
  const { busy, run } = useApiCall(notify);
  // The shape of the settings, as the glasses tell it.
  const [schema, setSchema] = useState<GlassSchema>({
    groups: [],
    fields: {},
    source: "local",
  });
  const [tab, setTab] = useState("");
  // The network cards of this machine, so one of them can be picked.
  const [interfaces, setInterfaces] = useState<string[]>([]);
  // The state of every setting while it is being saved.
  const [pending, setPending] = useState<Record<string, "saving" | "error">>({});
  const [errors, setErrors] = useState<Record<string, string>>({});
  // The words that are being typed.  They are kept here so the field
  // can be typed into, and saved with Enter or the button.
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const draftOf = (name: string, value: GlassValue): string =>
    drafts[name] ?? (value === undefined || value === null ? "" : String(value));
  const setDraft = (name: string, text: string) =>
    setDrafts((current) => ({ ...current, [name]: text }));
  const clearDraft = (name: string) =>
    setDrafts((current) => {
      const next = { ...current };
      delete next[name];
      return next;
    });
  // The settings that are hidden are shown by the button.
  const [revealed, setRevealed] = useState<Set<string>>(new Set());
  // The hotkey that is being recorded, if any.
  const [recording, setRecording] = useState("");
  // The modifiers are remembered while they are held, so the left and the
  // right side of the keyboard stay apart.

  const load = useCallback(async () => {
    try {
      const [shape, settings] = await Promise.all([
        api.glassSchema(),
        api.glassConfig(),
      ]);
      setSchema(shape ?? { groups: [], fields: {}, source: "local" });
      setConfig(settings.config ?? {});
      setAvailable(Boolean(settings.available));
      setCapturesDir(settings.captures_dir ?? "");
    } catch (error) {
      notify(errorWords(t, error), "error");
    }
  }, [notify, t]);

  // Deduplicate schema groups defensively so tabs can never render twice.
  const uniqueGroups = Array.from(new Set(schema.groups));

  // The first tab of the glasses is shown when the shape is known.
  useEffect(() => {
    if (uniqueGroups.length > 0 && !tab) {
      setTab(uniqueGroups[0]);
    }
  }, [uniqueGroups, tab]);

  useEffect(() => {
    void load();
    void api
      .glassInterfaces()
      .then((answer) => setInterfaces(answer.interfaces ?? []))
      .catch(() => setInterfaces([]));
  }, [load]);

  const valueOf = (group: string, key: string): GlassValue => {
    const section = (config as Record<string, unknown>)[group];
    if (!section || typeof section !== "object") return undefined;
    const value = (section as Record<string, unknown>)[key];
    if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") {
      return value;
    }
    if (Array.isArray(value)) return value.map((item) => String(item));
    return undefined;
  };

  /** The choices of a setting: the ones of the glasses or the cards. */
  const choicesOf = (field: GlassFieldSpec): string[] => {
    if (field.choices_from === "interfaces") {
      return interfaces;
    }
    return field.choices ?? [];
  };

  /**
   * Write one setting.  It is called when the field is left, so a word
   * is not sent with every letter.
   */
  const save = useCallback(
    async (group: string, field: GlassFieldSpec, value: GlassValue) => {
      const name = `${group}.${field.key}`;
      setPending((current) => ({ ...current, [name]: "saving" }));
      try {
        // 最新の設定から作る。閉じ込められた config は古いことがあり、
        // 続けて保存すると前の変更を消してしまう。
        const latest = configRef.current;
        const section = { ...((latest as Record<string, unknown>)[group] as object) };
        (section as Record<string, unknown>)[field.key] = value;
        configRef.current = {
          ...(latest as Record<string, unknown>),
          [group]: section,
        } as GlassConfig;
        const result = await api.saveGlassConfig({ [group]: section });
        configRef.current = result.config ?? configRef.current;
        setConfig(result.config ?? {});
        setErrors((current) => {
          const next = { ...current };
          delete next[name];
          return next;
        });
        setPending((current) => {
          const next = { ...current };
          delete next[name];
          return next;
        });
        notify(`${t("glass.saved")}: ${name}`, "ok");
      } catch (error) {
        setPending((current) => ({ ...current, [name]: "error" }));
        setErrors((current) => ({ ...current, [name]: (error as Error).message }));
        notify(errorWords(t, error), "error");
      }
    },
    [notify, t]
  );

  // The key that is pressed while a hotkey is recorded.
  const recordTokens = useCallback(
    (tokens: string[]) => {
      const result = toGlassHotkey(tokens);
      if (!result.spec) {
        notify(wordsOf(result), "error");
        return;
      }
      const field = schema.fields[tab]?.find((item) => item.key === recording);
      if (field) {
        void save(tab, field, result.spec);
      }
      setRecording("");
    },
    [tab, schema.fields, notify, save, recording]
  );

  useKeyRecorder({
    recording: recording !== "",
    onTokens: recordTokens,
    onCancel: () => setRecording(""),
  });

  // The words of the hotkey are said in the language of the user.
  const wordsOf = (result: GlassHotkey) => {
    if (!result.errorKey) return result.error;
    let words = t(result.errorKey as Parameters<typeof t>[0]);
    for (const [key, value] of Object.entries(result.errorParams)) {
      words = words.replace(`{${key}}`, value);
    }
    return words;
  };

  const pickFolder = async (field: GlassFieldSpec) => {
    await run(async () => {
      const answer = await api.pickFolder();
      if (!answer.path) {
        return;
      }
      await save(tab, field, answer.path);
      notify(`${t("glass.folderSet")}: ${answer.path}`, "ok");
    });
  };

  const remove = async (name: string) => {
    await run(async () => {
      await api.deleteGlassCapture(name);
      notify(`${t("glass.deleted")}: ${name}`, "ok");
      await query();
    });
  };

  // The filters of the pictures.  The server does the picking, so the
  // screen only sends what the user asked for.
  const [kind, setKind] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [order, setOrder] = useState("newest");
  const [total, setTotal] = useState(0);
  const [kinds, setKinds] = useState<Record<string, number>>({});
  const [selecting, setSelecting] = useState(false);
  const [chosen, setChosen] = useState<Set<string>>(new Set());
  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);
  // The kind of a picture, said in the language of the screen.
  const kindLabel = (kind: string): string => {
    if (kind === "ble") return t("glass.kindBle");
    if (kind === "fullres") return t("glass.kindFullres");
    if (kind === "ocr") return t("glass.kindOcr");
    if (kind === "live") return t("glass.kindLive");
    if (kind === "photo") return t("glass.kindPhoto");
    return kind;
  };

  const [opened, setOpened] = useState<GlassCapture | null>(null);
  // 開いている絵と、その前と後。
  const [openedAt, setOpenedAt] = useState(-1);
  const [zoomed, setZoomed] = useState(false);

  // 開いている絵の前後へ移る。
  const openTheNeighbour = (step: number) => {
    if (openedAt < 0) return;
    const next = openedAt + step;
    if (next < 0 || next >= captures.length) return;
    setOpened(captures[next]);
    setOpenedAt(next);
    setZoomed(false);
  };

  // The state of the Wi-Fi: of the glasses, and of this machine.  The
  // picture of the glasses comes over Wi-Fi, so these tell whether it
  // can come.
  const [wifi, setWifi] = useState<WifiStatus | null>(null);

  const loadWifi = useCallback(
    async (options?: { watch?: boolean; force?: boolean }) => {
      try {
        setWifi(await api.wifiStatus(options));
      } catch (error) {
        notify(errorWords(t, error), "error");
      }
    },
    [notify, t]
  );

  /** Ask the glasses right away, and wait for the answer. */
  const refreshNow = () => run(async () => {
    await loadWifi({ force: true });
    notify(t("glass.refreshed"), "ok");
  });

  // The Wi-Fi of the glasses is opened and this machine joins it, or it
  // is left.  The glasses answer over Bluetooth, so the button is only
  // there when they do.
  const joinTheGlassesWifi = () =>
    run(async () => {
      const answer = await api.connectGlassesWifi();
      if (!answer.ok) {
        notify(`${t("glass.wifiJoinFailed")}: ${answer.error}`, "error");
        return;
      }
      notify(
        `${t("glass.wifiJoined")}: ${answer.ssid} (${answer.interface})`,
        "ok"
      );
      await loadWifi();
    });

  const leaveTheGlassesWifi = () =>
    run(async () => {
      const answer = await api.disconnectGlassesWifi();
      if (!answer.ok) {
        notify(`${t("glass.wifiLeaveFailed")}: ${answer.error}`, "error");
        return;
      }
      notify(t("glass.wifiLeft"), "ok");
      await loadWifi();
    });

  const query = useCallback(async () => {
    try {
      const answer = await api.queryGlassCaptures({
        kind,
        date_from: dateFrom,
        date_to: dateTo,
        order,
      });
      setCaptures(answer.captures ?? []);
      setTotal(answer.total ?? 0);
      setKinds(answer.kinds ?? {});
      if (answer.captures_dir) {
        setCapturesDir(answer.captures_dir);
      }
    } catch (error) {
      notify(errorWords(t, error), "error");
    }
  }, [kind, dateFrom, dateTo, order, notify, t]);

  useEffect(() => {
    void query();
  }, [query]);

  useEffect(() => {
    // watch=1: 画面が開いているので、スリープ時間を待たずに聞き直す。
    // （待つと、画面が長く「未接続」のままになる。）
    void loadWifi({ watch: true });
    // グラスは後から答えることがある（電源が入った、電池が戻った）。
    // だから状態を聞き直す。10 秒마다。
    const timer = window.setInterval(() => void loadWifi({ watch: true }), 10000);
    return () => window.clearInterval(timer);
  }, [loadWifi]);

  const toggleChosen = (name: string) => {
    setChosen((current) => {
      const next = new Set(current);
      if (next.has(name)) {
        next.delete(name);
      } else {
        next.add(name);
      }
      return next;
    });
  };

  const deleteChosen = () => {
    if (chosen.size === 0) return;
    setConfirmDeleteOpen(true);
  };

  const executeDeleteChosen = async () => {
    const names = [...chosen];
    setConfirmDeleteOpen(false);
    if (names.length === 0) return;
    await run(async () => {
      const answer = await api.deleteGlassCaptures(names);
      notify(`${t("glass.deleted")}: ${answer.deleted.length}`, "ok");
      setChosen(new Set());
      await query();
    });
  };

  // 開いている絵は、矢印キーで前後へ、Esc で閉じる。
  useEffect(() => {
    if (!opened) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpened(null);
        return;
      }
      if (event.key === "ArrowLeft") {
        openTheNeighbour(-1);
        return;
      }
      if (event.key === "ArrowRight") {
        openTheNeighbour(1);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const savePicture = async (name: string) => {
    await run(async () => {
      const answer = await api.saveGlassPicture(name);
      if (answer.path) {
        notify(
          t("glass.pictureSaved").replace("{path}", answer.path),
          "ok"
        );
      } else {
        notify(t("glass.savePictureNothing"), "error");
      }
    });
  };

  const [tryStatus, setTryStatus] = useState<{
    tone: "idle" | "ok" | "error";
    text: string;
  } | null>(null);

  // The three things of the glasses are tried from here, so the user
  // can see that they work without leaving the screen.
  const tryGlass = (way: "ble" | "wifi" | "agent") =>
    run(async () => {
      const label =
        way === "ble"
          ? t("glass.tryBle")
          : way === "wifi"
            ? t("glass.tryWifi")
            : t("glass.tryAgent");
      setTryStatus({ tone: "idle", text: `${label}…` });
      try {
        const question = way === "agent" ? t("glass.tryQuestion") : "";
        const answer = await api.tryGlass(way, question);
        if (answer.error || !answer.ok) {
          const msg = `${t("glass.tryFailed")}: ${answer.error || t("glass.tryNothing")}`;
          setTryStatus({ tone: "error", text: msg });
          notify(msg, "error");
          return;
        }
        if (way === "agent") {
          const msg = `${t("glass.tryAgentOk")}: ${answer.answer}`;
          setTryStatus({ tone: "ok", text: msg });
          notify(msg, "ok");
          return;
        }
        const msg = `${t("glass.tryPhotoOk")}: ${answer.name}`;
        setTryStatus({ tone: "ok", text: msg });
        notify(msg, "ok");
        // The picture that was just taken is shown right away.
        await load();
      } catch (err) {
        const msg = `${t("glass.tryFailed")}: ${errorWords(t, err)}`;
        setTryStatus({ tone: "error", text: msg });
        notify(msg, "error");
      }
    });

  const testAgent = async () => {
    notify(t("glass.agentTesting"), "ok");
    await run(async () => {
      const answer = await api.testGlassAgent();
      if (answer.error || !answer.found) {
        notify(
          `${t("glass.agentTestFailed")}: ${answer.error || t("glass.agentTestNothing")}`,
          "error"
        );
        return;
      }
      const who = answer.is_provider
        ? `${t("glass.agentTestProvider")}: ${answer.source ?? answer.provider ?? ""}`
        : `${t("glass.agentTestCli")}: ${answer.cli}`;
      notify(`${t("glass.agentTestOk")}: ${answer.answer} (${who})`, "ok");
    });
  };

  const activeFields = (() => {
    const list = schema.fields[tab] ?? [];
    const seen = new Set<string>();
    return list.filter((item) => {
      if (seen.has(item.key)) return false;
      seen.add(item.key);
      return true;
    });
  })();

  return (
    <div className="glass-cockpit">
      <div className="glass-cockpit__left">
      <div className="glass-hero-grid">
        <Card
          title={t("glass.wifiStateTitle")}
          hint={t("glass.wifiStateHint")}
          aside={
            <>
              <button
                type="button"
                className="btn btn--small inline-icon-text"
                onClick={() => refreshNow()}
                disabled={busy}
                title={t("glass.refreshNowHint")}
              >
                <IconRefresh size={13} />
                <span>{t("glass.refreshNow")}</span>
              </button>
              {wifi?.glasses?.bluetooth_connected ? (
                wifi.glasses.connected ? (
                  <button
                    type="button"
                    className="btn btn--small"
                    onClick={() => void leaveTheGlassesWifi()}
                    disabled={busy}
                  >
                    {t("glass.wifiLeave")}
                  </button>
                ) : (
                  <button
                    type="button"
                    className="btn btn--small btn--primary"
                    onClick={() => void joinTheGlassesWifi()}
                    disabled={busy}
                    title={t("glass.wifiJoinHint")}
                  >
                    {t("glass.wifiJoin")}
                  </button>
                )
              ) : null}
            </>
          }
        >
          <div className="wifistate">
            <div className="wifistate__tile">
              <span className="field__label">{t("glass.wifiGlasses")}</span>
              <span className="wifistate__card">
                <span
                  className={`wifistate__dot${wifi?.glasses?.bluetooth_connected ? " wifistate__dot--on" : ""}`}
                  aria-hidden="true"
                />
                <span className="wifistate__cardname">Bluetooth</span>
                {wifi?.glasses?.bluetooth_connected ? (
                  <span className="wifistate__on">
                    <span className="wifistate__pill">{t("glass.wifiConnected")}</span>
                  </span>
                ) : (
                  <span className="wifistate__off">{t("glass.wifiNotConnected")}</span>
                )}
              </span>
              <span className="wifistate__card">
                <span
                  className={`wifistate__dot${wifi?.glasses?.connected ? " wifistate__dot--on" : ""}`}
                  aria-hidden="true"
                />
                <span className="wifistate__cardname">Wi-Fi</span>
                {wifi?.glasses?.connected ? (
                  <span className="wifistate__on">
                    <span className="wifistate__pill">{t("glass.wifiConnected")}</span>
                    <span className="wifistate__net">{wifi.glasses.ssid || "—"}</span>
                    <span className="wifistate__net">{wifi.glasses.ip || "—"}</span>
                    <span className="wifistate__net">
                      {t("glass.wifiCard")} {wifi.glasses.interface || "—"}
                    </span>
                  </span>
                ) : (
                  <span className="wifistate__off">{t("glass.wifiNotConnected")}</span>
                )}
              </span>
            </div>
            <div className="wifistate__tile">
              <span className="field__label">{t("glass.wifiPc")}</span>
              {(wifi?.cards ?? []).map((card) => (
                <span key={card.name} className="wifistate__card">
                  <span
                    className={`wifistate__dot${card.connected ? " wifistate__dot--on" : ""}`}
                    aria-hidden="true"
                  />
                  <span className="wifistate__cardname">{card.name}</span>
                  {card.connected ? (
                    <span className="wifistate__on">
                      <span className="wifistate__net">{card.ssid || "—"}</span>
                      <span className="wifistate__net">{card.band || "—"}</span>
                      <span className="wifistate__net">ch{card.channel}</span>
                      <span className="wifistate__net num">{card.signal}%</span>
                    </span>
                  ) : (
                    <span className="wifistate__off">{t("glass.wifiNotConnected")}</span>
                  )}
                </span>
              ))}
            </div>
          </div>
        </Card>

        <Card title={t("glass.tryTitle")} hint={t("glass.tryHint")}>
          <div className="glass-try-grid">
            <button
              type="button"
              className="glass-try-btn"
              onClick={() => void tryGlass("ble")}
              disabled={busy}
            >
              <span className="glass-try-btn__icon" aria-hidden="true">
                <IconCamera size={16} />
              </span>
              <span>{t("glass.tryBle")}</span>
            </button>
            <button
              type="button"
              className="glass-try-btn"
              onClick={() => void tryGlass("wifi")}
              disabled={busy}
            >
              <span className="glass-try-btn__icon" aria-hidden="true">
                <IconZap size={16} />
              </span>
              <span>{t("glass.tryWifi")}</span>
            </button>
            <button
              type="button"
              className="glass-try-btn"
              onClick={() => void tryGlass("agent")}
              disabled={busy}
            >
              <span className="glass-try-btn__icon" aria-hidden="true">
                <IconSpark size={16} />
              </span>
              <span>{t("glass.tryAgent")}</span>
            </button>
          </div>
          {tryStatus ? (
            <div
              role={tryStatus.tone === "error" ? "alert" : "status"}
              className={
                tryStatus.tone === "error"
                  ? "logline logline--error"
                  : "muted"
              }
              style={{ marginTop: 8, fontSize: 12 }}
            >
              {tryStatus.text}
            </div>
          ) : null}
        </Card>
      </div>

      <Card
        title={t("glass.title")}
        hint={t("glass.hint")}
        aside={
          <Pill tone={available ? "ok" : "warn"}>
            {available ? t("glass.ready") : t("glass.missing")}
          </Pill>
        }
      >
        {!available ? <p className="muted">{t("glass.missingHint")}</p> : null}
        <div className="glass-tabrail" role="tablist" aria-label={t("glass.title")}>
          {uniqueGroups.map((group) => {
            const count = new Set((schema.fields[group] ?? []).map((item) => item.key)).size;
            return (
              <button
                type="button"
                role="tab"
                aria-selected={tab === group}
                key={group}
                className={`glasstab${tab === group ? " glasstab--on" : ""}`}
                onClick={() => setTab(group)}
              >
                <span>{t(`glass.tab${group[0].toUpperCase()}${group.slice(1)}` as never)}</span>
                <span className="glasstab__count num">{count}</span>
              </button>
            );
          })}
        </div>
        <div className="glassgroup__fields">
          {activeFields.map((field) => {
            const name = `${tab}.${field.key}`;
            const value = valueOf(tab, field.key);
            const choices = choicesOf(field);
            const label =
              language === "ja"
                ? field.label_ja
                : language === "zh"
                  ? field.label_zh
                  : field.label_en;
            const help =
              language === "ja"
                ? field.help_ja
                : language === "zh"
                  ? field.help_zh
                  : field.help_en;
            const state = pending[name];
            const error = errors[name];
            // The settings that the code does not read, and the ones that
            // the quality check holds, are shown with the reason.
            const note = field.readonly
              ? field.key === "voice_mic_device" ||
                field.key === "tts_engine" ||
                field.key === "tts_lock_voice" ||
                field.key === "tts_normalize_loudness" ||
                field.key === "keep_media_on_glasses"
                ? t("glass.readonlyQa")
                : t("glass.readonlyUnused")
              : "";
            const isBool = field.kind === "bool";
            const savedText =
              field.kind === "list"
                ? Array.isArray(value)
                  ? value.join(", ")
                  : ""
                : value === undefined || value === null
                  ? ""
                  : String(value);
            const hasDraft = Object.prototype.hasOwnProperty.call(drafts, name);
            const isFieldDirty =
              !isBool &&
              hasDraft &&
              (field.kind === "password"
                ? drafts[name].trim() !== "" && drafts[name].trim() !== "********"
                : drafts[name] !== savedText);
            const common = {
              className: `glassfield${isBool ? " glassfield--bool" : ""}${
                isFieldDirty ? " glassfield--dirty" : ""
              }`,
            };
            const body = () => {
              if (field.kind === "bool") {
                return (
                  <Toggle
                    checked={Boolean(value)}
                    title={label}
                    onChange={(next) => void save(tab, field, next)}
                  />
                );
              }
              if (field.kind === "enum" || choices.length > 0) {
                return (
                  <select
                    className="input"
                    value={String(value ?? "")}
                    disabled={field.readonly}
                    onChange={(event) =>
                      void save(tab, field, event.target.value)
                    }
                  >
                    {choices.length === 0 ? (
                      <option value="">{String(value ?? "")}</option>
                    ) : null}
                    {choices.map((choice) => {
                      const labelMap =
                        language === "ja"
                          ? field.choice_labels_ja
                          : language === "zh"
                            ? field.choice_labels_zh
                            : field.choice_labels_en;
                      const display = labelMap?.[choice] || choice;
                      return (
                        <option key={choice} value={choice}>
                          {display}
                        </option>
                      );
                    })}
                  </select>
                );
              }
              if (field.kind === "number") {
                const saveNumber = () => {
                  const text = drafts[name] ?? (value === undefined ? "" : String(value));
                  if (text === "") {
                    clearDraft(name);
                    return;
                  }
                  const nextVal = Number(text);
                  clearDraft(name);
                  if (value !== undefined && Number(value) === nextVal) return;
                  void save(tab, field, nextVal);
                };
                return (
                  <span className="glassfield__record">
                    <input
                      className="input input--mono"
                      type="number"
                      value={draftOf(name, value)}
                      disabled={field.readonly}
                      min={field.minimum ?? undefined}
                      max={field.maximum ?? undefined}
                      step={field.step ?? undefined}
                      onChange={(event) => setDraft(name, event.target.value)}
                      onBlur={() => saveNumber()}
                      onKeyDown={(event) => {
                        if (event.key === "Enter") {
                          event.preventDefault();
                          saveNumber();
                        }
                      }}
                    />
                    <button
                      type="button"
                      className={`btn btn--small${isFieldDirty ? " btn--primary" : ""}`}
                      onClick={() => saveNumber()}
                      disabled={field.readonly}
                      title={t("glass.saveHint")}
                    >
                      {t("glass.save")}
                    </button>
                  </span>
                );
              }
              if (field.kind === "list") {
                const saveList = (text: string) => {
                  const nextItems = text
                    .split(",")
                    .map((item) => item.trim())
                    .filter(Boolean);
                  const prevItems = Array.isArray(value) ? value : [];
                  clearDraft(name);
                  if (
                    nextItems.length === prevItems.length &&
                    nextItems.every((item, idx) => item === prevItems[idx])
                  ) {
                    return;
                  }
                  void save(tab, field, nextItems);
                };
                return (
                  <input
                    className="input input--mono"
                    value={draftOf(
                      name,
                      Array.isArray(value) ? value.join(", ") : ""
                    )}
                    disabled={field.readonly}
                    onChange={(event) => setDraft(name, event.target.value)}
                    onBlur={(event) => saveList(event.target.value)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter") {
                        event.preventDefault();
                        saveList((event.target as HTMLInputElement).value);
                      }
                    }}
                  />
                );
              }
              if (tab === "hotkeys" && field.kind === "text") {
                // The hotkeys of the glasses are recorded, so they are
                // written the way the glasses know them.
                return (
                  <span className="glassfield__record">
                    <input
                      className="input input--mono"
                      value={draftOf(name, value)}
                      disabled={field.readonly}
                      onChange={(event) => setDraft(name, event.target.value)}
                      onBlur={(event) => {
                        clearDraft(name);
                        // The glasses stop listening when they read a
                        // hotkey they cannot use, so it is refused here.
                        const result = checkGlassHotkey(event.target.value);
                        if (!result.spec) {
                          notify(wordsOf(result), "error");
                          return;
                        }
                        void save(tab, field, result.spec);
                      }}
                    />
                    <button
                      type="button"
                      className={`btn btn--small${
                        recording === field.key ? " btn--primary" : ""
                      }`}
                      onClick={() =>
                        setRecording(recording === field.key ? "" : field.key)
                      }
                      disabled={field.readonly}
                    >
                      {t("buttons.record")}
                    </button>
                    {/* The hotkey can be cleared, so the glasses do not
                        use it any more.  An empty hotkey is not read by
                        the glasses, so they leave it alone. */}
                    <button
                      type="button"
                      className="btn btn--small"
                      onClick={() => void save(tab, field, "")}
                      disabled={field.readonly}
                      title={t("glass.hotkey.clearHint")}
                    >
                      {t("glass.hotkey.clear")}
                    </button>
                  </span>
                );
              }
              const saveText = (text: string) => {
                if (field.kind === "password") {
                  const trimmed = text.trim();
                  if (!trimmed || trimmed === "********") return;
                  clearDraft(name);
                  setRevealed((current) => {
                    const next = new Set(current);
                    next.delete(name);
                    return next;
                  });
                  void save(tab, field, trimmed);
                  return;
                }
                clearDraft(name);
                if (String(value ?? "") === text) return;
                void save(tab, field, text);
              };
              return (
                <input
                  className="input input--mono"
                  type={
                    field.kind === "password" && !revealed.has(name)
                      ? "password"
                      : "text"
                  }
                  value={draftOf(name, value)}
                  disabled={field.readonly}
                  onChange={(event) => setDraft(name, event.target.value)}
                  onBlur={(event) => saveText(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") {
                      event.preventDefault();
                      saveText((event.target as HTMLInputElement).value);
                    }
                  }}
                />
              );
            };
            return (
              <div {...common} key={field.key}>
                {isBool ? null : (
                  <div className="glassfield__head">
                    <span className="glassfield__name">{label}</span>
                    {isFieldDirty ? (
                      <span className="unsaved-pill">未保存</span>
                    ) : null}
                  </div>
                )}
                {body()}
                {field.kind === "password" ? (
                  <span className="glassfield__secret-bar">
                    <button
                      type="button"
                      className="glassfield__reveal"
                      onClick={() =>
                        setRevealed((current) => {
                          const next = new Set(current);
                          if (next.has(name)) {
                            next.delete(name);
                          } else {
                            next.add(name);
                          }
                          return next;
                        })
                      }
                    >
                      {revealed.has(name) ? t("glass.hide") : t("glass.show")}
                    </button>
                    <button
                      type="button"
                      className="btn btn--small btn--primary"
                      disabled={
                        field.readonly ||
                        !drafts[name] ||
                        drafts[name].trim() === "" ||
                        drafts[name].trim() === "********"
                      }
                      onClick={() => {
                        const raw = drafts[name] ?? "";
                        const trimmed = raw.trim();
                        if (!trimmed || trimmed === "********") return;
                        clearDraft(name);
                        setRevealed((current) => {
                          const next = new Set(current);
                          next.delete(name);
                          return next;
                        });
                        void save(tab, field, trimmed);
                      }}
                    >
                      {t("glass.save")}
                    </button>
                  </span>
                ) : null}
                {field.kind === "path" ? (
                  <button
                    type="button"
                    className="glassfield__reveal"
                    onClick={() => void pickFolder(field)}
                    disabled={field.readonly || busy}
                    title={t("glass.pickFolder")}
                  >
                    {t("glass.pickFolder")}
                  </button>
                ) : null}
                {help ? <span className="glassfield__help">{help}</span> : null}
                {field.kind === "number" &&
                field.minimum !== null &&
                field.maximum !== null ? (
                  <span className="glassfield__help">
                    {t("glass.rangeHint")
                      .replace("{minimum}", String(field.minimum))
                      .replace("{maximum}", String(field.maximum))}
                    {field.unit ? ` ${field.unit}` : ""}
                  </span>
                ) : null}
                {note ? <span className="glassfield__note">{note}</span> : null}
                {state === "saving" ? (
                  <span className="glassfield__state">保存中…</span>
                ) : null}
                {state === "error" ? (
                  <span className="glassfield__state glassfield__state--error">
                    {error}
                  </span>
                ) : null}
              </div>
            );
          })}
        </div>
        {tab === "agent" ? (
          <div className="glass-actions">
            <button
              type="button"
              className="btn btn--small btn--primary inline-icon-text"
              onClick={() => void testAgent()}
              disabled={busy}
            >
              <IconSpark size={13} />
              <span>{t("glass.agentTest")}</span>
            </button>
          </div>
        ) : null}
      </Card>
      </div>
      <div className="glass-cockpit__right">
      <Card
        title={t("glass.capturesTitle")}
        hint={capturesDir}
        aside={
          <button
            type="button"
            className="btn btn--small"
            onClick={() => void query()}
            disabled={busy}
            title={t("glass.refreshHint")}
          >
            {t("glass.refresh")}
          </button>
        }
      >
        <div className="gallerybar">
          <span className="field__label">{t("glass.filterKind")}</span>
          <div className="gallerybar__chips">
            {(["", "ble", "fullres", "ocr", "live", "photo"] as const).map((item) => (
              <button
                type="button"
                key={item || "all"}
                className={`chip${kind === item ? " chip--on" : ""}`}
                onClick={() => setKind(item)}
              >
                {item === ""
                  ? t("glass.filterAll")
                  : t(`glass.kind${item[0].toUpperCase()}${item.slice(1)}` as never)}
                {item === "" ? "" : ` ${kinds[item] ?? 0}`}
              </button>
            ))}
          </div>
          <div className="gallerybar__dates">
            <label>
              {t("glass.filterDateFrom")}
              <input
                className="input"
                type="date"
                value={dateFrom}
                onChange={(event) => setDateFrom(event.target.value)}
              />
            </label>
            <label>
              {t("glass.filterDateTo")}
              <input
                className="input"
                type="date"
                value={dateTo}
                onChange={(event) => setDateTo(event.target.value)}
              />
            </label>
            <label>
              {t("glass.filterOrder")}
              <select
                className="input"
                value={order}
                onChange={(event) => setOrder(event.target.value)}
              >
                <option value="newest">{t("glass.orderNewest")}</option>
                <option value="oldest">{t("glass.orderOldest")}</option>
              </select>
            </label>
            <button
              type="button"
              className={`btn${selecting ? " btn--primary" : ""}`}
              onClick={() => setSelecting(!selecting)}
            >
              {t("glass.selectMode")}
            </button>
            {selecting ? (
              <button
                type="button"
                className="btn btn--primary"
                onClick={() => void deleteChosen()}
                disabled={busy || chosen.size === 0}
              >
                {t("glass.deleteSelected")} ({chosen.size})
              </button>
            ) : null}
          </div>
          <p className="muted">
            {t("glass.shownCount")
              .replace("{total}", String(total))
              .replace("{shown}", String(captures.length))}
          </p>
        </div>
        {captures.length > 0 ? (
          <div className="gallery">
            {captures.map((capture) => (
              <figure className="gallery__item" key={capture.name}>
                {selecting ? (
                  <label className="gallery__pick">
                    <input
                      type="checkbox"
                      checked={chosen.has(capture.name)}
                      onChange={() => toggleChosen(capture.name)}
                    />
                  </label>
                ) : null}
                <button
                  type="button"
                  className="gallery__open"
                  onClick={() => {
                    setOpened(capture);
                    setOpenedAt(captures.findIndex((item) => item.name === capture.name));
                    setZoomed(false);
                  }}
                >
                  {capture.kind ? (
                    <span className="gallery__kind">{kindLabel(capture.kind)}</span>
                  ) : null}
                  <img
                    className="gallery__image"
                    src={`/api/glass/captures/${encodeURIComponent(capture.name)}`}
                    alt={capture.name}
                    loading="lazy"
                    // 絵は切らない。実際の比率のまま、窓から
                    // はみ出さない大きさで書く。
                    style={
                      capture.width && capture.height
                        ? { aspectRatio: `${capture.width} / ${capture.height}` }
                        : undefined
                    }
                  />
                </button>
                <figcaption className="gallery__caption">
                  <span className="gallery__name">{capture.name}</span>
                  <span className="gallery__when">{capture.taken_at ?? ""}</span>
                  {capture.width && capture.height ? (
                    <span className="gallery__dims">
                      {capture.width}×{capture.height}
                    </span>
                  ) : null}
                  <span className="gallery__size">
                    {Math.round((capture.bytes ?? 0) / 1024)} KB
                  </span>
                </figcaption>
                <button
                  className="gallery__remove"
                  onClick={() => void remove(capture.name)}
                  disabled={busy}
                  title={t("glass.delete")}
                >
                  <IconX size={13} />
                </button>
              </figure>
            ))}
          </div>
        ) : (
          <p className="muted">{t("glass.noCaptures")}</p>
        )}
      </Card>
      </div>

      {opened
        ? createPortal(
            <div
              className="lightbox"
          role="dialog"
          aria-modal="true"
        >
          <div className="lightbox__panel">
            <div className="lightbox__stage">
              {openedAt > 0 ? (
                <button
                  type="button"
                  className="lightbox__step lightbox__step--before"
                  onClick={() => openTheNeighbour(-1)}
                  aria-label={t("glass.previousPicture")}
                  title={t("glass.previousPicture")}
                >
                  ‹
                </button>
              ) : null}
              <img
                className={
                  "lightbox__image" + (zoomed ? " lightbox__image--zoomed" : "")
                }
                src={`/api/glass/captures/${encodeURIComponent(opened.name)}?full=1`}
                alt={opened.name}
                onClick={() => setZoomed((current) => !current)}
                onWheel={(event) => {
                  if (event.deltaY < 0) setZoomed(true);
                  if (event.deltaY > 0) setZoomed(false);
                }}
              />
              {openedAt >= 0 && openedAt < captures.length - 1 ? (
                <button
                  type="button"
                  className="lightbox__step lightbox__step--after"
                  onClick={() => openTheNeighbour(1)}
                  aria-label={t("glass.nextPicture")}
                  title={t("glass.nextPicture")}
                >
                  ›
                </button>
              ) : null}
            </div>
            <div className="lightbox__meta">
              <p className="lightbox__name">{opened.name}</p>
              <p className="muted">{opened.taken_at ?? ""}</p>
              <p className="muted">
                {Math.round((opened.bytes ?? 0) / 1024)} KB
                {opened.width ? ` · ${opened.width}×${opened.height}` : ""}
              </p>
              <div className="lightbox__buttons">
                <button
                  type="button"
                  className="btn"
                  onClick={() => void savePicture(opened.name)}
                  disabled={busy}
                  title={t("glass.savePicture")}
                >
                  {t("glass.savePicture")}
                </button>
                <button
                  type="button"
                  className="btn"
                  onClick={() => setZoomed((current) => !current)}
                >
                  {zoomed ? t("glass.zoomOut") : t("glass.zoomIn")}
                </button>
                <button
                  type="button"
                  className="btn"
                  onClick={() => setOpened(null)}
                >
                  {t("glass.close")}
                </button>
              </div>
              </div>
            </div>
          </div>,
          document.body,
        )
        : null}
      <ConfirmDialog
        open={confirmDeleteOpen}
        title={t("glass.delete")}
        message={t("glass.deleteConfirm").replace("{count}", String(chosen.size))}
        confirmLabel={t("glass.delete")}
        danger
        onConfirm={() => void executeDeleteChosen()}
        onCancel={() => setConfirmDeleteOpen(false)}
      />
    </div>
  );
}
