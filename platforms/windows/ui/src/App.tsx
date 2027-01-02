import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, type AppConfig, type AppState, type GlassLiveStatus, type KeyBindings } from "./api/client";
import { sameConfig } from "./configChanged";
import { I18nProvider, LANGUAGES, useI18n, type Language } from "./i18n";
import { glassesBatteryText } from "./components/glassesStrip";
import { Toast } from "./components/Primitives";
import { IconBook, IconCamera, IconGlobe, IconLoader, IconRefresh, IconWrench, IconZap } from "./components/Icons";
import { ButtonsSection } from "./sections/ButtonsSection";
import { SettingsSection } from "./sections/SettingsSection";
import { DoctorSection } from "./sections/DoctorSection";
import { StatusSection } from "./sections/StatusSection";
import { HelpSection } from "./sections/HelpSection";
import { ProfilePanel } from "./sections/ProfilePanel";
import { PresetSection } from "./sections/PresetSection";
import { GlassSection } from "./sections/GlassSection";
import { ChatSection } from "./sections/ChatSection";
import { IconSection } from "./sections/IconSection";
import { KeyMonitor } from "./sections/KeyMonitor";
import { useAppEvents } from "./components/useAppEvents";
import { GlassesWifiPrompt } from "./components/GlassesWifiPrompt";

type SectionId =
  | "buttons"
  | "presets"
  | "glass"
  | "chat"
  | "settings"
  | "doctor"
  | "monitor"
  | "status"
  | "icons"
  | "help";

const SECTION_IDS: SectionId[] = [
  "buttons",
  "presets",
  "glass",
  "chat",
  "settings",
  "doctor",
  "monitor",
  "status",
  "icons",
  "help",
];

type Theme = "dark" | "light";

const THEME_STORAGE_KEY = "mivibe.theme";

// The version of the window when the application cannot be reached.  The
// test of the packages keeps it the same as the one of the application.
const FALLBACK_VERSION = "0.7.42";

function readStoredTheme(): Theme {
  try {
    const stored = window.localStorage.getItem(THEME_STORAGE_KEY);
    if (stored === "dark" || stored === "light") {
      return stored;
    }
  } catch {
    // a browser without storage keeps the default theme
  }
  return "dark";
}

function sectionFromHash(): SectionId {
  const raw = window.location.hash.replace("#", "").trim();
  if (raw === "about") return "help";
  if (raw === "preset-picker") return "buttons";
  return (SECTION_IDS as string[]).includes(raw) ? (raw as SectionId) : "buttons";
}

const SECTION_GLYPHS: Record<SectionId, string> = {
  buttons: "01",
  presets: "02",
  monitor: "03",
  chat: "04",
  glass: "05",
  settings: "06",
  status: "07",
  doctor: "08",
  icons: "09",
  help: "10",
};

interface ToastState {
  message: string;
  tone: "ok" | "error";
}

function Shell() {
  const { t, language, setLanguage } = useI18n();
  const [section, setSection] = useState<SectionId>(sectionFromHash);
  const [theme, setTheme] = useState<Theme>(readStoredTheme);
  const [state, setState] = useState<AppState | null>(null);
  const [liveStatus, setLiveStatus] = useState<GlassLiveStatus | null>(null);
  const [bindings, setBindings] = useState<KeyBindings>({});
  const [toast, setToast] = useState<ToastState | null>(null);
  const [loadError, setLoadError] = useState("");
  const [showWifiPrompt, setShowWifiPrompt] = useState(false);
  const [wifiPromptBusy, setWifiPromptBusy] = useState(false);
  const [wifiAlreadyConnected, setWifiAlreadyConnected] = useState(false);
  const [stripBusy, setStripBusy] = useState<"glasses" | "wifi" | "live" | null>(null);
  const prevGlassesBtRef = useRef(false);
  const wifiPromptDismissedRef = useRef(false);
  // While a mapping is being edited the poll must not overwrite it.
  const bindingsDirty = useRef(false);
  // The same goes for the settings: the save button only shows up when
  // something was changed, so the changes must not be overwritten.
  const configDirty = useRef(false);
  // 最後に保存された設定（ref）。手で元に戻したかを見るのに使う。
  const savedConfigRef = useRef<AppConfig>({});
  // The settings as they were written, so the window can tell whether
  // something was changed.
  const [savedConfig, setSavedConfig] = useState<AppConfig | null>(null);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, theme);
    } catch {
      // a browser without storage simply forgets the choice
    }
  }, [theme]);

  // the tray asks for a section through the address hash
  useEffect(() => {
    const sync = () => setSection(sectionFromHash());
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, []);

  // 前の表示のタイマーを止めてから新しいのを出す。止めないと、
  // 前のトーストの 3.2 秒が新しいトーストを早く消してしまう。
  const toastTimer = useRef<number | null>(null);
  const notify = useCallback((message: string, tone: "ok" | "error") => {
    setToast({ message, tone });
    if (toastTimer.current !== null) {
      window.clearTimeout(toastTimer.current);
    }
    toastTimer.current = window.setTimeout(() => {
      toastTimer.current = null;
      setToast(null);
    }, 3200);
  }, []);

  const stateSeqRef = useRef(0);
  const loadState = useCallback(async () => {
    const seq = ++stateSeqRef.current;
    try {
      const next = await api.state();
      if (seq !== stateSeqRef.current) return;
      setLoadError("");
      setState((current) => {
        if (!current) return next;
        if (configDirty.current) {
          // 手で元に戻したなら、もう「触っている」ではない。下ろさないと、
          // 二度と画面の設定が更新されなくなる。
          if (sameConfig(current.config ?? {}, savedConfigRef.current)) {
            configDirty.current = false;
            return next;
          }
          // The user is changing the settings, so they are not overwritten.
          return { ...next, config: current.config };
        }
        return next;
      });
      if (!configDirty.current) {
        // The settings of the process are the ones that were written.
        setSavedConfig(next.config ?? {});
        savedConfigRef.current = next.config ?? {};
      }
      setBindings((current) =>
        bindingsDirty.current ? current : next.bindings ?? {}
      );
    } catch (error) {
      // A window without the API would look empty, so the reason is shown.
      setLoadError((error as Error).message);
    }
  }, []);

  const glassesBtConnected = state?.glasses_bluetooth === true;
  const glassesStartupBleCheck = state?.config?.glasses_startup_ble_check !== false;
  const glassesStartupWifiMode: "prompt" | "auto" | "off" =
    state?.config?.glasses_startup_wifi_mode === "auto" ||
    state?.config?.glasses_startup_wifi_mode === "off"
      ? state.config.glasses_startup_wifi_mode
      : "prompt";
  const handleConfirmGlassesWifiRef = useRef<(wifiUpOverride?: boolean) => Promise<void>>(
    async () => undefined
  );

  useEffect(() => {
    let alive = true;
    void api
      .glassLiveStatus?.()
      .then((st) => {
        if (alive && st) setLiveStatus(st);
      })
      .catch(() => undefined);
    const onLiveEvent = (ev: Event) => {
      const detail = (ev as CustomEvent<GlassLiveStatus>).detail;
      if (alive && detail) setLiveStatus(detail);
    };
    window.addEventListener("mivibe:live", onLiveEvent);
    return () => {
      alive = false;
      window.removeEventListener("mivibe:live", onLiveEvent);
    };
  }, []);

  // When PC Bluetooth connects to HS600-0A9F, respect startup BLE/Wi-Fi settings:
  // - glasses_startup_ble_check: whether to call refreshGlasses() automatically
  // - glasses_startup_wifi_mode: "prompt" (5s countdown) | "auto" | "off"
  useEffect(() => {
    const wasConnected = prevGlassesBtRef.current;
    prevGlassesBtRef.current = glassesBtConnected;
    if (!glassesBtConnected) {
      wifiPromptDismissedRef.current = false;
      setShowWifiPrompt(false);
      return;
    }
    if (wasConnected || wifiPromptDismissedRef.current) {
      return;
    }
    let alive = true;
    if (glassesStartupBleCheck) {
      void api.refreshGlasses?.().catch(() => undefined);
    }
    if (glassesStartupWifiMode === "off") {
      return () => {
        alive = false;
      };
    }
    void api
      .wifiStatus?.({ watch: true })
      .then(async (wifi) => {
        if (!alive || wifiPromptDismissedRef.current) return;
        const wifiUp = Boolean(wifi && (wifi.glasses_connected || wifi.glasses?.connected));
        let liveUp = false;
        try {
          const live = await api.glassLiveStatus?.();
          liveUp = Boolean(live && live.status === "live");
        } catch {
          liveUp = false;
        }
        if (!alive || wifiPromptDismissedRef.current) return;
        if (wifiUp && liveUp) return;
        setWifiAlreadyConnected(wifiUp);
        if (glassesStartupWifiMode === "auto") {
          void handleConfirmGlassesWifiRef.current(wifiUp);
          return;
        }
        setShowWifiPrompt(true);
      })
      .catch(() => {
        if (!alive || wifiPromptDismissedRef.current) return;
        setWifiAlreadyConnected(false);
        if (glassesStartupWifiMode === "auto") {
          void handleConfirmGlassesWifiRef.current(false);
          return;
        }
        setShowWifiPrompt(true);
      });
    return () => {
      alive = false;
    };
  }, [glassesBtConnected, glassesStartupBleCheck, glassesStartupWifiMode]);

  const handleConfirmGlassesWifi = useCallback(async (wifiUpOverride?: boolean) => {
    setWifiPromptBusy(true);
    wifiPromptDismissedRef.current = true;
    const isWifiUp = typeof wifiUpOverride === "boolean" ? wifiUpOverride : wifiAlreadyConnected;
    try {
      // Run Wi-Fi AP connect (4.25s hardware boot) and Live WS start in parallel!
      const wifiTask = isWifiUp
        ? Promise.resolve({ ok: true, error: "" })
        : api.connectGlassesWifi();
      const liveTask = api.glassLiveStart
        ? api.glassLiveStart("auto_connect")
        : Promise.resolve({ ok: false, error: "Live 開始 API が利用できません" });
      const [wifiSettled, liveSettled] = await Promise.allSettled([wifiTask, liveTask]);

      let wifiOk = isWifiUp;
      if (wifiSettled.status === "fulfilled") {
        wifiOk = Boolean(wifiSettled.value?.ok);
        if (!wifiOk) {
          notify(`${t("glass.btPromptFailed")}: ${wifiSettled.value?.error || ""}`, "error");
        }
      } else {
        wifiOk = false;
        notify(`${t("glass.btPromptFailed")}: ${(wifiSettled.reason as Error)?.message || ""}`, "error");
      }

      let liveOk = false;
      let liveErr = "";
      if (liveSettled.status === "fulfilled") {
        liveOk = Boolean(liveSettled.value?.ok);
        if (!liveOk) liveErr = liveSettled.value?.error || "Live 開始に失敗しました";
      } else {
        liveOk = false;
        liveErr = liveSettled.reason instanceof Error ? liveSettled.reason.message : String(liveSettled.reason);
      }
      if (wifiOk && liveOk) {
        notify(t("glass.btPromptConnected"), "ok");
      } else if (wifiOk && !liveOk) {
        notify(`Wi-Fi は接続済みですが Live 開始に失敗: ${liveErr}`, "error");
      } else if (liveOk) {
        notify(t("glass.btPromptLiveOnlyStarted"), "ok");
      } else if (liveErr) {
        notify(`Live 開始に失敗: ${liveErr}`, "error");
      }
      setShowWifiPrompt(false);
      void loadState();
    } catch (error) {
      notify(`${t("glass.btPromptFailed")}: ${(error as Error).message}`, "error");
    } finally {
      setWifiPromptBusy(false);
    }
  }, [loadState, notify, t, wifiAlreadyConnected]);

  handleConfirmGlassesWifiRef.current = handleConfirmGlassesWifi;

  const handleDismissGlassesWifi = useCallback(() => {
    wifiPromptDismissedRef.current = true;
    setShowWifiPrompt(false);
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
          ["presets", t("nav.presets")],
          ["glass", t("nav.glass")],
          ["chat", t("nav.chat")],
          ["settings", t("nav.settings")],
          ["doctor", t("nav.doctor")],
          ["monitor", t("nav.monitor")],
          ["status", t("nav.status")],
          ["icons", t("nav.icons")],
          ["help", t("nav.about")],
        ] as [SectionId, string][]
      ).map(([id, label]) => ({ id, label })),
    [t]
  );

  const titles: Record<SectionId, string> = {
    buttons: t("nav.buttons"),
    presets: t("nav.presets"),
    glass: t("nav.glass"),
    chat: t("nav.chat"),
    settings: t("nav.settings"),
    doctor: t("nav.doctor"),
    monitor: t("nav.monitor"),
    status: t("nav.status"),
    icons: t("nav.icons"),
    help: t("nav.about"),
  };

  const hints: Record<SectionId, string> = {
    buttons: t("buttons.hint"),
    presets: t("preset.detailHint"),
    glass: t("glass.hint"),
    chat: t("chat.hint"),
    settings: t("app.subtitle"),
    doctor: t("doctor.hint"),
    monitor: t("monitor.hint"),
    status: t("status.title"),
    icons: t("icon.hint"),
    help: t("help.editHint"),
  };

  // The remote switches to the profile that the screen selected, so the
  // window only has to report the change.
  useAppEvents(
    () => undefined,
    () => {
      void loadState();
    },
    () => {
      void loadState();
    }
  );

  const status = state?.status ?? {};

  // The name of a profile of the user, so the window never shows an id.
  const presetNames = state?.preset_names ?? {};
  const nameOfPreset = (id: string) => presetNames[id] ?? id;

  // The version comes from the process that owns the configuration, so the
  // window and the application can never tell different versions.
  const version = String(state?.config?.version ?? FALLBACK_VERSION);

  // The devices that are connected, with the battery they have left.
  const battery = state?.battery ?? {};
  const remoteBattery = battery.remote;
  const glassesBattery = battery.glasses;
  const glassesCharging = state?.glasses_charging === true;
  const glassesWifi = state?.glasses_wifi;
  const glassesBleHeld = Boolean(glassesWifi?.ble_held);
  const glassesBleConnected =
    state?.glasses_bluetooth === true ||
    glassesWifi?.bluetooth_connected === true ||
    glassesBleHeld;
  const glassesWifiConnected = Boolean(glassesWifi?.connected);
  const glassesWifiSsid = String(glassesWifi?.ssid || "");

  let liveText = t("status.liveOffline");
  let liveTone: "ok" | "warn" | "error" | "off" = "off";
  let liveTitle = "";
  if (liveStatus?.status === "live" && liveStatus?.last_error) {
    liveText = t("status.liveActive");
    liveTone = "warn";
    liveTitle = `[${liveStatus.last_error.at}] ${liveStatus.last_error.message}`;
  } else if (liveStatus?.last_error) {
    liveText = t("status.liveError");
    liveTone = "error";
    liveTitle = `[${liveStatus.last_error.at}] ${liveStatus.last_error.message}`;
  } else if (liveStatus?.remote_voice_active) {
    liveText = t("status.liveRemoteMic");
    liveTone = "warn";
  } else if (liveStatus?.status === "live") {
    liveText = t("status.liveActive");
    liveTone = "ok";
  } else if (
    liveStatus?.status === "starting" ||
    liveStatus?.status === "connecting" ||
    liveStatus?.status === "reconnecting"
  ) {
    liveText = t("status.liveConnecting");
    liveTone = "warn";
  } else if (liveStatus?.wakeup_enabled || liveStatus?.status === "wakeup") {
    liveText = t("status.liveStandby");
    liveTone = "ok";
  } else if (liveStatus?.ws_running) {
    liveText = t("status.liveOff");
    liveTone = "off";
  }

  const handleStripRefreshGlasses = useCallback(async () => {
    if (stripBusy) return;
    setStripBusy("glasses");
    try {
      const res = await api.refreshGlasses?.();
      await loadState();
      const bat = typeof res?.battery === "number" ? ` · ${res.battery}%` : "";
      const bleLabel = res?.charging
        ? t("status.charging")
        : res?.bluetooth
          ? t("status.connected")
          : t("status.notConnected");
      notify(`${t("status.glassesRefreshed")}: ${bleLabel}${bat}`, "ok");
    } catch (error) {
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    } finally {
      setStripBusy(null);
    }
  }, [loadState, notify, stripBusy, t]);

  const handleStripToggleWifi = useCallback(async () => {
    if (stripBusy) return;
    const currentlyConnected = Boolean(state?.glasses_wifi?.connected);
    setStripBusy("wifi");
    try {
      const res = currentlyConnected
        ? await api.disconnectGlassesWifi?.()
        : await api.connectGlassesWifi?.();
      if (res && !res.ok) {
        notify(`${t("glass.btPromptFailed")}: ${res.error || ""}`, "error");
      } else {
        notify(
          currentlyConnected
            ? t("status.wifiDisconnectedToast")
            : t("status.wifiConnectedToast"),
          "ok"
        );
      }
      await loadState();
    } catch (error) {
      notify(`${t("glass.btPromptFailed")}: ${(error as Error).message}`, "error");
    } finally {
      setStripBusy(null);
    }
  }, [loadState, notify, state?.glasses_wifi?.connected, stripBusy, t]);

  const handleStripToggleLive = useCallback(async () => {
    if (stripBusy) return;
    const isRunning =
      liveStatus?.status === "live" ||
      liveStatus?.status === "starting" ||
      liveStatus?.status === "connecting" ||
      liveStatus?.status === "reconnecting";
    setStripBusy("live");
    try {
      const res = isRunning
        ? await api.glassLiveStop?.()
        : await api.glassLiveStart?.("manual");
      if (res && !res.ok) {
        notify(`${t("common.error")}: ${res.error || ""}`, "error");
      } else {
        notify(
          isRunning ? t("status.liveStoppedToast") : t("status.liveStartedToast"),
          "ok"
        );
      }
      const next = await api.glassLiveStatus?.().catch(() => null);
      if (next) setLiveStatus(next);
    } catch (error) {
      notify(`${t("common.error")}: ${(error as Error).message}`, "error");
    } finally {
      setStripBusy(null);
    }
  }, [liveStatus?.status, notify, stripBusy, t]);

  const strip: Array<{
    label: string;
    alive: boolean;
    tone?: "ok" | "warn" | "error" | "off";
    text?: string;
    title?: string;
    testId?: string;
    busy?: boolean;
    actionKind?: "refresh" | "toggle";
    onClick?: () => void;
  }> = [
    { label: t("status.bridge"), alive: Boolean(status.bridge_alive) },
    { label: t("status.audio"), alive: Boolean(status.audio_alive) },
    { label: t("status.tap"), alive: true },
    {
      label: t("status.batteryRemote"),
      alive: typeof remoteBattery === "number",
      text:
        typeof remoteBattery === "number"
          ? `${t("status.connected")} · ${remoteBattery}%`
          : t("status.notConnected"),
    },
    {
      label: t("status.batteryGlasses"),
      // The battery is one thing and the connection is another: the
      // glasses can answer over Bluetooth and still have no battery to
      // tell.  And the battery is often an old number, so the strip
      // must not say "connected" when they do not answer.
      alive: glassesBleConnected || glassesCharging,
      tone: glassesCharging ? "warn" : glassesBleConnected ? "ok" : "off",
      text: glassesBatteryText(
        glassesBattery,
        glassesBleConnected,
        t("status.connected"),
        t("status.notConnected"),
        glassesCharging,
        t("status.charging")
      ),
      title: glassesCharging
        ? `${t("status.charging")}${typeof glassesBattery === "number" ? ` · ${glassesBattery}%` : ""} · ${t("status.clickRefreshGlasses")}`
        : t("status.clickRefreshGlasses"),
      testId: "strip-glasses-battery",
      busy: stripBusy === "glasses",
      actionKind: glassesCharging ? "toggle" : "refresh",
      onClick: () => void handleStripRefreshGlasses(),
    },
    {
      label: t("status.glassesBle"),
      alive: glassesBleConnected,
      text: glassesBleHeld
        ? t("status.bleHeld")
        : glassesBleConnected
          ? t("status.connected")
          : t("status.notConnected"),
      title: t("status.clickRefreshGlasses"),
      testId: "strip-glasses-ble",
      busy: stripBusy === "glasses",
      actionKind: "refresh",
      onClick: () => void handleStripRefreshGlasses(),
    },
    {
      label: t("status.glassesWifi"),
      alive: glassesWifiConnected,
      text: glassesWifiConnected ? t("status.connected") : t("status.notConnected"),
      title: glassesWifiSsid
        ? `${glassesWifiSsid} · ${glassesWifiConnected ? t("status.clickDisconnectWifi") : t("status.clickConnectWifi")}`
        : glassesWifiConnected
          ? t("status.clickDisconnectWifi")
          : t("status.clickConnectWifi"),
      testId: "strip-glasses-wifi",
      busy: stripBusy === "wifi",
      actionKind: "toggle",
      onClick: () => void handleStripToggleWifi(),
    },
    {
      label: t("status.liveCall"),
      alive: liveTone === "ok" || liveTone === "warn",
      tone: liveTone,
      text: liveText,
      title: liveTitle
        ? `${liveTitle} · ${liveStatus?.status === "live" ? t("status.clickStopLive") : t("status.clickStartLive")}`
        : liveStatus?.status === "live" ||
            liveStatus?.status === "starting" ||
            liveStatus?.status === "connecting" ||
            liveStatus?.status === "reconnecting"
          ? t("status.clickStopLive")
          : t("status.clickStartLive"),
      testId: "strip-live-call",
      busy: stripBusy === "live",
      actionKind: "toggle",
      onClick: () => void handleStripToggleLive(),
    },
    {
      label: t("preset.active"),
      alive: true,
      text: nameOfPreset(String(state?.config?.active_preset ?? "")) || "—",
    },
  ];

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

        <nav className="rail__nav" aria-label="Primary navigation">
          {(
            [
              {
                label: language === "ja" ? "操作・カスタマイズ" : language === "zh" ? "操作与定制" : "Control",
                ids: ["buttons", "presets", "monitor"] as SectionId[],
              },
              {
                label: language === "ja" ? "AI グラス" : language === "zh" ? "AI 眼镜" : "AI Glasses",
                ids: ["chat", "glass"] as SectionId[],
              },
              {
                label: language === "ja" ? "システム" : language === "zh" ? "系统" : "System",
                ids: ["settings", "status", "doctor", "icons", "help"] as SectionId[],
              },
            ] as const
          ).map((group) => (
            <div className="rail__group" key={group.label}>
              <div className="rail__group-label">{group.label}</div>
              {group.ids
                .map((id) => sections.find((item) => item.id === id))
                .filter((item): item is (typeof sections)[number] => Boolean(item))
                .map((item) => (
                  <button
                    key={item.id}
                    className={`rail__item${
                      section === item.id ? " rail__item--active" : ""
                    }`}
                    aria-current={section === item.id ? "page" : undefined}
                    onClick={() => {
                      setSection(item.id);
                      window.location.hash = item.id;
                    }}
                  >
                    <span className="rail__glyph">{SECTION_GLYPHS[item.id]}</span>
                    <span>{item.label}</span>
                  </button>
                ))}
            </div>
          ))}
        </nav>

        <div className="rail__foot">
          <div className="rail__version num">v{version}</div>
          <div>Xiaomi Remote 2 Pro · AI Glasses</div>
        </div>
      </aside>

      <main className="main">
        <header className="topbar">
          <h1 className="topbar__title">{titles[section]}</h1>
          <span className="topbar__hint">{hints[section]}</span>
          <span className="topbar__spacer" />
          <div className="themeswitch">
            <button
              className={`themeswitch__button${
                theme === "dark" ? " themeswitch__button--active" : ""
              }`}
              title={t("theme.dark")}
              aria-label={t("theme.dark")}
              onClick={() => setTheme("dark")}
            >
              <svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true">
                <path
                  d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5Z"
                  fill="currentColor"
                />
              </svg>
            </button>
            <button
              className={`themeswitch__button${
                theme === "light" ? " themeswitch__button--active" : ""
              }`}
              title={t("theme.light")}
              aria-label={t("theme.light")}
              onClick={() => setTheme("light")}
            >
              <svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true">
                <circle cx="12" cy="12" r="4.2" fill="currentColor" />
                <g stroke="currentColor" strokeWidth="1.7" strokeLinecap="round">
                  <path d="M12 2.6v2.2M12 19.2v2.2M2.6 12h2.2M19.2 12h2.2" />
                  <path d="M5.4 5.4l1.6 1.6M17 17l1.6 1.6M18.6 5.4L17 7M7 17l-1.6 1.6" />
                </g>
              </svg>
            </button>
          </div>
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

        <div className="strip">
          {strip.map((item) => {
            const stateTone =
              item.tone ?? (item.alive ? "ok" : "off");
            const toneClass =
              stateTone === "error"
                ? " strip__value--error"
                : stateTone === "warn"
                  ? " strip__value--warn"
                  : stateTone === "off"
                    ? " strip__value--off"
                    : "";
            const inner = (
              <>
                <span className="strip__label">
                  <span className={`strip__dot strip__dot--${stateTone}`} aria-hidden="true" />
                  <span className="strip__label-text">{item.label}</span>
                  {item.onClick ? (
                    <span className="strip__action" aria-hidden="true">
                      {item.busy ? (
                        <IconLoader size={11} />
                      ) : item.actionKind === "refresh" ? (
                        <IconRefresh size={11} />
                      ) : (
                        <IconZap size={11} />
                      )}
                    </span>
                  ) : null}
                </span>
                <span className={`strip__value num${toneClass}`}>
                  {item.text ?? (item.alive ? t("status.running") : t("status.stopped"))}
                </span>
              </>
            );
            if (item.onClick) {
              return (
                <button
                  type="button"
                  key={item.label}
                  data-testid={item.testId}
                  className={`strip__item strip__item--${stateTone} strip__item--interactive${
                    item.busy ? " strip__item--busy" : ""
                  }`}
                  title={item.title}
                  aria-busy={item.busy || undefined}
                  disabled={stripBusy !== null}
                  onClick={item.onClick}
                >
                  {inner}
                </button>
              );
            }
            return (
              <div
                className={`strip__item strip__item--${stateTone}`}
                key={item.label}
                title={item.title}
              >
                {inner}
              </div>
            );
          })}
        </div>

        <div className="content">
          {loadError ? (
            <div className="banner" role="alert">
              <span className="banner__label">{t("common.error")}</span>
              <span className="banner__text">{loadError}</span>
              <button
                className="banner__close"
                aria-label={t("common.close")}
                onClick={() => setLoadError("")}
              >
                ×
              </button>
            </div>
          ) : null}
          <div className="content__inner" key={section}>
            {section === "buttons" ? (
              <>
                <ProfilePanel
                  active={String(state?.config?.active_preset ?? "")}
                  onChanged={() => void loadState()}
                  notify={notify}
                />
                <ButtonsSection
                  bindings={bindings}
                  onBindingsChange={setBindings}
                  onDirtyChange={(dirty) => {
                    bindingsDirty.current = dirty;
                  }}
                  notify={notify}
                  voiceHotkey={String(state?.config?.voice_hotkey ?? "rightalt")}
                  cycleTarget={nameOfPreset(String(state?.cycle_target ?? ""))}
                  voice={state?.config?.voice}
                />
              </>
            ) : null}
            {section === "presets" ? (
              <PresetSection
                active={String(state?.config?.active_preset ?? "")}
                onChanged={() => void loadState()}
                notify={notify}
              />
            ) : null}
            {section === "glass" ? <GlassSection notify={notify} /> : null}
            {section === "chat" ? <ChatSection notify={notify} /> : null}
            {section === "settings" ? (
              <SettingsSection
                config={state?.config ?? {}}
                dirty={
                  savedConfig !== null &&
                  !sameConfig(state?.config ?? {}, savedConfig)
                }
                autostart={
                  state?.autostart ?? { enabled: false, command: "" }
                }
                onConfigChange={(config) => {
                  configDirty.current = true;
                  setState((current) =>
                    current ? { ...current, config } : current
                  );
                }}
                onConfigSaved={() => {
                  configDirty.current = false;
                  savedConfigRef.current = state?.config ?? {};
                  setSavedConfig(state?.config ?? {});
                }}
                onConfigDiscard={() => {
                  configDirty.current = false;
                  if (savedConfig) {
                    setState((current) =>
                      current ? { ...current, config: savedConfig } : current
                    );
                  }
                }}
                notify={notify}
              />
            ) : null}
            {section === "doctor" ? <DoctorSection /> : null}
            {section === "monitor" ? <KeyMonitor /> : null}
            {section === "status" ? (
              <StatusSection
                state={state}
                notify={notify}
                onChanged={() => void loadState()}
              />
            ) : null}
            {section === "icons" ? <IconSection notify={notify} /> : null}
            {section === "help" ? (
              <HelpSection
                config={state?.config ?? null}
                onConfigChange={(config) =>
                  setState((current) =>
                    current ? { ...current, config } : current
                  )
                }
                notify={notify}
              />
            ) : null}
          </div>
        </div>
      </main>

      {showWifiPrompt ? (
        <GlassesWifiPrompt
          busy={wifiPromptBusy}
          wifiAlreadyConnected={wifiAlreadyConnected}
          countdownSec={5}
          onConnect={() => void handleConfirmGlassesWifi()}
          onLater={handleDismissGlassesWifi}
        />
      ) : null}

      {(() => {
        const tool = liveStatus?.active_tool;
        if (!tool) return null;
        const isObsidian = tool.name.startsWith("claudian_");
        const isWeb = tool.name === "web_search";
        const isPhoto =
          tool.name === "capture_ble_photo" ||
          tool.name === "capture_wifi_photo" ||
          tool.name === "vision_image";
        const icon = isObsidian ? (
          <IconBook size={18} />
        ) : isWeb ? (
          <IconGlobe size={18} />
        ) : isPhoto ? (
          <IconCamera size={18} />
        ) : (
          <IconWrench size={18} />
        );
        const base = isObsidian
          ? "Obsidian"
          : isWeb
            ? "Web 検索"
            : isPhoto
              ? "AI グラス撮影"
              : tool.name;
        const statusText =
          tool.status === "running"
            ? "検索・実行中…"
            : tool.status === "error"
              ? "エラー"
              : "完了";
        const tone =
          tool.status === "error"
            ? " live-popup--error"
            : tool.status === "running"
              ? " live-popup--running"
              : " live-popup--done";
        return (
          <div
            className={`live-popup${tone}`}
            role={tool.status === "error" ? "alert" : "status"}
            aria-live="polite"
            data-testid="live-tool-popup"
          >
            <span className="live-popup__icon" aria-hidden="true">
              {icon}
            </span>
            <div className="live-popup__body">
              <div className="live-popup__title">
                {base} · {statusText}
              </div>
              {tool.query ? (
                <div className="live-popup__detail">{tool.query}</div>
              ) : tool.error ? (
                <div className="live-popup__detail">{tool.error}</div>
              ) : null}
            </div>
          </div>
        );
      })()}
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
