import { useCallback, useEffect, useRef, useState } from "react";
import {
  api,
  type GlassCapture,
  type GlassConfig,
  type GlassFieldSpec,
  type GlassSchema,
} from "../api/client";
import { useI18n } from "../i18n";
import { Card, Pill, Toggle } from "../components/Primitives";
import {
  MODIFIER_CODES,
  keyTokensFromCode,
} from "../components/keyRecorder";
import { checkGlassHotkey, toGlassHotkey } from "../glassHotkey";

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
  const [captures, setCaptures] = useState<GlassCapture[]>([]);
  const [capturesDir, setCapturesDir] = useState("");
  const [available, setAvailable] = useState(false);
  const [busy, setBusy] = useState(false);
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
  // The settings that are hidden are shown by the button.
  const [revealed, setRevealed] = useState<Set<string>>(new Set());
  // The hotkey that is being recorded, if any.
  const [recording, setRecording] = useState("");
  // The modifiers are remembered while they are held, so the left and the
  // right side of the keyboard stay apart.
  const heldModifiers = useRef<string[]>([]);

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
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    }
  }, [notify, t]);

  // The first tab of the glasses is shown when the shape is known.
  useEffect(() => {
    const groups = schema.groups;
    if (groups.length > 0 && !tab) {
      setTab(groups[0]);
    }
  }, [schema.groups, tab]);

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
        const section = { ...((config as Record<string, unknown>)[group] as object) };
        (section as Record<string, unknown>)[field.key] = value;
        const result = await api.saveGlassConfig({ [group]: section });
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
        notify(`${t("common.error")}: ${(error as Error).message}`, "error");
      }
    },
    [config, notify, t]
  );

  // The key that is pressed while a hotkey is recorded.
  useEffect(() => {
    if (!recording) return;

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.code === "Escape") {
        // The escape key stops the recording, it is not a hotkey.
        event.preventDefault();
        event.stopPropagation();
        heldModifiers.current = [];
        setRecording("");
        return;
      }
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
      const result = toGlassHotkey(tokens);
      if (!result.spec) {
        notify(result.error, "error");
        return;
      }
      const field = schema.fields[tab]?.find((item) => item.key === recording);
      if (field) {
        void save(tab, field, result.spec);
      }
      setRecording("");
    };

    const onKeyUp = (event: KeyboardEvent) => {
      const held = heldModifiers.current;
      const index = held.indexOf(event.code);
      if (index >= 0) held.splice(index, 1);
    };

    window.addEventListener("keydown", onKeyDown, true);
    window.addEventListener("keyup", onKeyUp, true);
    return () => {
      window.removeEventListener("keydown", onKeyDown, true);
      window.removeEventListener("keyup", onKeyUp, true);
    };
  }, [recording, tab, schema.fields, notify, save]);

  const remove = async (name: string) => {
    setBusy(true);
    try {
      await api.deleteGlassCapture(name);
      notify(`${t("glass.deleted")}: ${name}`, "ok");
      await query();
    } catch (error) {
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    } finally {
      setBusy(false);
    }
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
  const [opened, setOpened] = useState<GlassCapture | null>(null);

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
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    }
  }, [kind, dateFrom, dateTo, order, notify, t]);

  useEffect(() => {
    void query();
  }, [query]);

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

  const deleteChosen = async () => {
    const names = [...chosen];
    if (names.length === 0) return;
    const question = t("glass.deleteConfirm").replace("{count}", String(names.length));
    if (!window.confirm(question)) {
      return;
    }
    setBusy(true);
    try {
      const answer = await api.deleteGlassCaptures(names);
      notify(`${t("glass.deleted")}: ${answer.deleted.length}`, "ok");
      setChosen(new Set());
      await query();
    } catch (error) {
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    } finally {
      setBusy(false);
    }
  };

  const savePicture = async (name: string) => {
    setBusy(true);
    try {
      const answer = await api.saveGlassPicture(name);
      if (answer.path) {
        notify(
          t("glass.pictureSaved").replace("{path}", answer.path),
          "ok"
        );
      } else {
        notify(t("glass.savePictureNothing"), "error");
      }
    } catch (error) {
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    } finally {
      setBusy(false);
    }
  };

  const testAgent = async () => {
    setBusy(true);
    notify(t("glass.agentTesting"), "ok");
    try {
      const answer = await api.testGlassAgent();
      if (answer.error || !answer.found) {
        notify(
          `${t("glass.agentTestFailed")}: ${answer.error || t("glass.agentTestNothing")}`,
          "error"
        );
        return;
      }
      notify(`${t("glass.agentTestOk")}: ${answer.answer}`, "ok");
    } catch (error) {
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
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
        <div className="glasstabs">
          {schema.groups.map((group) => (
            <button
              type="button"
              key={group}
              className={`glasstab${tab === group ? " glasstab--on" : ""}`}
              onClick={() => setTab(group)}
            >
              {t(`glass.tab${group[0].toUpperCase()}${group.slice(1)}` as never)}
            </button>
          ))}
        </div>
        <div className="glassgroup__fields">
          {(schema.fields[tab] ?? []).map((field) => {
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
            const common = {
              className: "glassfield",
              key: field.key,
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
                    {choices.map((choice) => (
                      <option key={choice} value={choice}>
                        {choice}
                      </option>
                    ))}
                  </select>
                );
              }
              if (field.kind === "number") {
                return (
                  <input
                    className="input input--mono"
                    type="number"
                    value={value === undefined ? "" : String(value)}
                    disabled={field.readonly}
                    min={field.minimum ?? undefined}
                    max={field.maximum ?? undefined}
                    step={field.step ?? undefined}
                    onBlur={(event) => {
                      const text = event.target.value;
                      if (text === "") return;
                      void save(tab, field, Number(text));
                    }}
                  />
                );
              }
              if (field.kind === "list") {
                return (
                  <input
                    className="input input--mono"
                    value={Array.isArray(value) ? value.join(", ") : ""}
                    disabled={field.readonly}
                    onBlur={(event) =>
                      void save(
                        tab,
                        field,
                        event.target.value
                          .split(",")
                          .map((item) => item.trim())
                          .filter(Boolean)
                      )
                    }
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
                      value={value === undefined || value === null ? "" : String(value)}
                      disabled={field.readonly}
                      onBlur={(event) => {
                        // The glasses stop listening when they read a
                        // hotkey they cannot use, so it is refused here.
                        const result = checkGlassHotkey(event.target.value);
                        if (!result.spec) {
                          notify(result.error, "error");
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
                      onClick={() => {
                        heldModifiers.current = [];
                        setRecording(recording === field.key ? "" : field.key);
                      }}
                      disabled={field.readonly}
                    >
                      {t("buttons.record")}
                    </button>
                  </span>
                );
              }
              return (
                <input
                  className="input input--mono"
                  type={
                    field.kind === "password" && !revealed.has(name)
                      ? "password"
                      : "text"
                  }
                  value={value === undefined || value === null ? "" : String(value)}
                  disabled={field.readonly}
                  onBlur={(event) => void save(tab, field, event.target.value)}
                />
              );
            };
            return (
              <div {...common}>
                <span className="glassfield__name">{label}</span>
                {body()}
                {field.kind === "password" ? (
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
                  <span className="glassfield__state">…</span>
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
          <div className="glasstabs">
            <button
              type="button"
              className="btn btn--small"
              onClick={() => void testAgent()}
              disabled={busy}
            >
              {t("glass.agentTest")}
            </button>
          </div>
        ) : null}
      </Card>

      <Card title={t("glass.capturesTitle")} hint={capturesDir}>
        <div className="gallerybar">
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
                  onClick={() => setOpened(capture)}
                >
                  <img
                    className="gallery__image"
                    src={`/api/glass/captures/${encodeURIComponent(capture.name)}`}
                    alt={capture.name}
                    loading="lazy"
                  />
                </button>
                <figcaption className="gallery__caption">
                  <span className="gallery__name">{capture.name}</span>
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
                  ✕
                </button>
              </figure>
            ))}
          </div>
        ) : (
          <p className="muted">{t("glass.noCaptures")}</p>
        )}
      </Card>

      {opened ? (
        <div className="lightbox" role="dialog" aria-modal="true">
          <div className="lightbox__panel">
            <img
              className="lightbox__image"
              src={`/api/glass/captures/${encodeURIComponent(opened.name)}`}
              alt={opened.name}
            />
            <div className="lightbox__meta">
              <p className="lightbox__name">{opened.name}</p>
              <p className="muted">{opened.taken_at ?? ""}</p>
              <p className="muted">
                {Math.round((opened.bytes ?? 0) / 1024)} KB
                {opened.width ? ` · ${opened.width}×${opened.height}` : ""}
              </p>
              <button
                type="button"
                className="btn"
                onClick={() => void savePicture(opened.name)}
                disabled={busy}
                title={t("glass.savePicture")}
              >
                {t("glass.savePicture")}
              </button>
            </div>
            <button
              type="button"
              className="btn"
              onClick={() => setOpened(null)}
            >
              {t("glass.close")}
            </button>
          </div>
        </div>
      ) : null}
    </>
  );
}
