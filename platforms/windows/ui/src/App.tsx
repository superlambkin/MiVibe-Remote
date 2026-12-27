import { useCallback, useEffect, useMemo, useState } from "react";
import { api, type AppState, type KeyBindings } from "./api/client";
import { I18nProvider, LANGUAGES, useI18n, type Language } from "./i18n";
import { Toast } from "./components/Primitives";
import { ButtonsSection } from "./sections/ButtonsSection";
import { SettingsSection } from "./sections/SettingsSection";
import { DoctorSection } from "./sections/DoctorSection";
import { StatusSection } from "./sections/StatusSection";
import { AboutSection } from "./sections/AboutSection";

type SectionId = "buttons" | "settings" | "doctor" | "status" | "about";

const SECTION_IDS: SectionId[] = [
  "buttons",
  "settings",
  "doctor",
  "status",
  "about",
];

function sectionFromHash(): SectionId {
  const raw = window.location.hash.replace("#", "").trim();
  return (SECTION_IDS as string[]).includes(raw) ? (raw as SectionId) : "buttons";
}

const SECTION_GLYPHS: Record<SectionId, string> = {
  buttons: "01",
  settings: "02",
  doctor: "03",
  status: "04",
  about: "05",
};

interface ToastState {
  message: string;
  tone: "ok" | "error";
}

function Shell() {
  const { t, language, setLanguage } = useI18n();
  const [section, setSection] = useState<SectionId>(sectionFromHash);
  const [state, setState] = useState<AppState | null>(null);
  const [bindings, setBindings] = useState<KeyBindings>({});
  const [toast, setToast] = useState<ToastState | null>(null);

  // the tray asks for a section through the address hash
  useEffect(() => {
    const sync = () => setSection(sectionFromHash());
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, []);

  const notify = useCallback((message: string, tone: "ok" | "error") => {
    setToast({ message, tone });
    window.setTimeout(() => setToast(null), 3200);
  }, []);

  const loadState = useCallback(async () => {
    try {
      const next = await api.state();
      setState(next);
      setBindings(next.bindings ?? {});
    } catch {
      setState(null);
    }
  }, []);

  useEffect(() => {
    void loadState();
    const handler = () => void loadState();
    window.addEventListener("mivibe:state", handler);
    const timer = window.setInterval(() => void loadState(), 5000);
    return () => {
      window.removeEventListener("mivibe:state", handler);
      window.clearInterval(timer);
    };
  }, [loadState]);

  const sections = useMemo(
    () =>
      (
        [
          ["buttons", t("nav.buttons")],
          ["settings", t("nav.settings")],
          ["doctor", t("nav.doctor")],
          ["status", t("nav.status")],
          ["about", t("nav.about")],
        ] as [SectionId, string][]
      ).map(([id, label]) => ({ id, label })),
    [t]
  );

  const titles: Record<SectionId, string> = {
    buttons: t("nav.buttons"),
    settings: t("nav.settings"),
    doctor: t("nav.doctor"),
    status: t("nav.status"),
    about: t("nav.about"),
  };

  const hints: Record<SectionId, string> = {
    buttons: t("buttons.hint"),
    settings: t("app.subtitle"),
    doctor: t("doctor.hint"),
    status: t("status.title"),
    about: t("about.note"),
  };

  return (
    <div className="app">
      <aside className="rail">
        <div className="rail__brand">
          <div className="rail__mark">M</div>
          <div>
            <div className="rail__title">{t("app.title")}</div>
            <div className="rail__subtitle">{t("app.subtitle")}</div>
          </div>
        </div>

        <nav className="rail__nav">
          {sections.map((item) => (
            <button
              key={item.id}
              className={`rail__item${
                section === item.id ? " rail__item--active" : ""
              }`}
              onClick={() => {
                setSection(item.id);
                window.location.hash = item.id;
              }}
            >
              <span className="rail__glyph">{SECTION_GLYPHS[item.id]}</span>
              <span>{item.label}</span>
            </button>
          ))}
        </nav>

        <div className="rail__foot">
          <div>MiVibeRemote 0.1.21</div>
          <div>GPL-3.0 · fork of wyuzhi/MiVibe-Remote</div>
        </div>
      </aside>

      <main className="main">
        <header className="topbar">
          <h1 className="topbar__title">{titles[section]}</h1>
          <span className="topbar__hint">{hints[section]}</span>
          <span className="topbar__spacer" />
          <div className="langswitch">
            {LANGUAGES.map((item) => (
              <button
                key={item.id}
                className={`langswitch__button${
                  language === item.id ? " langswitch__button--active" : ""
                }`}
                onClick={() => setLanguage(item.id as Language)}
              >
                {item.native}
              </button>
            ))}
          </div>
        </header>

        <div className="content">
          <div className="content__inner" key={section}>
            {section === "buttons" ? (
              <ButtonsSection
                bindings={bindings}
                onBindingsChange={setBindings}
                notify={notify}
              />
            ) : null}
            {section === "settings" ? (
              <SettingsSection
                config={state?.config ?? {}}
                autostart={
                  state?.autostart ?? { enabled: false, command: "" }
                }
                onConfigChange={(config) =>
                  setState((current) =>
                    current ? { ...current, config } : current
                  )
                }
                notify={notify}
              />
            ) : null}
            {section === "doctor" ? <DoctorSection /> : null}
            {section === "status" ? <StatusSection state={state} /> : null}
            {section === "about" ? (
              <AboutSection config={state?.config ?? null} />
            ) : null}
          </div>
        </div>
      </main>

      {toast ? <Toast message={toast.message} tone={toast.tone} /> : null}
    </div>
  );
}

export default function App() {
  return (
    <I18nProvider>
      <Shell />
    </I18nProvider>
  );
}
