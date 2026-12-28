import { useCallback, useEffect, useState } from "react";
import { api, type GlassCapture, type GlassConfig } from "../api/client";
import { useI18n } from "../i18n";
import { Card, Pill } from "../components/Primitives";

type GlassValue = string | number | boolean | string[] | undefined;

interface GlassField {
  group: string;
  key: string;
  type: "text" | "number" | "toggle" | "list";
}

/** The settings that are shown, in the order they are shown. */
const FIELDS: GlassField[] = [
  { group: "glasses", key: "name", type: "text" },
  { group: "glasses", key: "address", type: "text" },
  { group: "wifi", key: "home_ssid", type: "text" },
  { group: "wifi", key: "ap_host", type: "text" },
  { group: "wifi", key: "ap_password", type: "text" },
  { group: "wifi", key: "keep_connected", type: "toggle" },
  { group: "hotkeys", key: "capture_ble_photo", type: "text" },
  { group: "hotkeys", key: "capture_wifi_fullres", type: "text" },
  { group: "hotkeys", key: "toggle_voice_agent", type: "text" },
  { group: "audio", key: "asr_url", type: "text" },
  { group: "audio", key: "language", type: "text" },
  { group: "audio", key: "tts_engine", type: "text" },
  { group: "audio", key: "tts_voice", type: "text" },
  { group: "audio", key: "voice_trigger_enabled", type: "toggle" },
  { group: "agent", key: "provider", type: "text" },
  { group: "agent", key: "save_captures_dir", type: "text" },
  { group: "image", key: "ble_preset", type: "text" },
  { group: "image", key: "wifi_preset", type: "text" },
  { group: "image", key: "rotate_deg", type: "number" },
];

const GROUPS = ["glasses", "wifi", "hotkeys", "audio", "agent", "image"];

/**
 * The AI glasses of POC_028.
 *
 * The glasses keep their own settings, so this screen reads them and
 * writes them back.  The pictures they took are shown here as well.
 */
export function GlassSection({
  notify,
}: {
  notify: (message: string, tone: "ok" | "error") => void;
}) {
  const { t } = useI18n();
  const [config, setConfig] = useState<GlassConfig>({});
  const [captures, setCaptures] = useState<GlassCapture[]>([]);
  const [capturesDir, setCapturesDir] = useState("");
  const [available, setAvailable] = useState(false);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const settings = await api.glassConfig();
      setConfig(settings.config ?? {});
      setAvailable(Boolean(settings.available));
      setCapturesDir(settings.captures_dir ?? "");
      const pictures = await api.glassCaptures();
      setCaptures(pictures.captures ?? []);
      if (pictures.captures_dir) {
        setCapturesDir(pictures.captures_dir);
      }
    } catch (error) {
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    }
  }, [notify, t]);

  useEffect(() => {
    void load();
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

  const save = async (group: string, key: string, value: GlassValue) => {
    setBusy(true);
    try {
      const section = { ...((config as Record<string, unknown>)[group] as object) };
      (section as Record<string, unknown>)[key] = value;
      const result = await api.saveGlassConfig({ [group]: section });
      setConfig(result.config ?? {});
      notify(`${t("glass.saved")}: ${group}.${key}`, "ok");
    } catch (error) {
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    } finally {
      setBusy(false);
    }
  };

  const remove = async (name: string) => {
    setBusy(true);
    try {
      await api.deleteGlassCapture(name);
      notify(`${t("glass.deleted")}: ${name}`, "ok");
      await load();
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
        {GROUPS.map((group) => {
          const fields = FIELDS.filter((field) => field.group === group);
          if (fields.length === 0) return null;
          return (
            <div className="glassgroup" key={group}>
              <p className="field__label">{t(`glass.group.${group}` as never)}</p>
              <div className="glassgroup__fields">
                {fields.map((field) => {
                  const value = valueOf(field.group, field.key);
                  if (field.type === "toggle") {
                    return (
                      <label className="glassfield" key={field.key}>
                        <span className="glassfield__name">{field.key}</span>
                        <input
                          type="checkbox"
                          checked={Boolean(value)}
                          onChange={(event) =>
                            void save(field.group, field.key, event.target.checked)
                          }
                          disabled={busy}
                        />
                      </label>
                    );
                  }
                  if (field.type === "list") {
                    return (
                      <label className="glassfield" key={field.key}>
                        <span className="glassfield__name">{field.key}</span>
                        <input
                          className="input input--mono"
                          value={Array.isArray(value) ? value.join(", ") : ""}
                          onChange={(event) =>
                            void save(
                              field.group,
                              field.key,
                              event.target.value
                                .split(",")
                                .map((item) => item.trim())
                                .filter(Boolean)
                            )
                          }
                          disabled={busy}
                        />
                      </label>
                    );
                  }
                  return (
                    <label className="glassfield" key={field.key}>
                      <span className="glassfield__name">{field.key}</span>
                      <input
                        className="input input--mono"
                        type={field.type === "number" ? "number" : "text"}
                        value={value === undefined ? "" : String(value)}
                        onChange={(event) =>
                          void save(
                            field.group,
                            field.key,
                            field.type === "number"
                              ? Number(event.target.value)
                              : event.target.value
                          )
                        }
                        disabled={busy}
                      />
                    </label>
                  );
                })}
              </div>
            </div>
          );
        })}
      </Card>

      <Card title={t("glass.capturesTitle")} hint={capturesDir}>
        {captures.length > 0 ? (
          <div className="gallery">
            {captures.map((capture) => (
              <figure className="gallery__item" key={capture.name}>
                <img
                  className="gallery__image"
                  src={`/api/glass/captures/${encodeURIComponent(capture.name)}`}
                  alt={capture.name}
                  loading="lazy"
                />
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
    </>
  );
}
