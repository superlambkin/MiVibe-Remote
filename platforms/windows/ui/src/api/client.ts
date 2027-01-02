export interface AppConfig {
  version?: string;
  address?: string;
  gain_db?: number;
  active_preset?: string;
  /** The profile the application loads at the start. */
  startup_profile?: string;
  /** Whether to auto-check AI glasses BLE/battery on startup (default true). */
  glasses_startup_ble_check?: boolean;
  /** Startup / BT-connect Wi-Fi & Live behavior: prompt | auto | off (default prompt). */
  glasses_startup_wifi_mode?: "prompt" | "auto" | "off";
  raw_mapping_enabled?: boolean;
  voice_shortcut_enabled?: boolean;
  voice_trigger_mode?: string;
  voice_hotkey?: string;
  voice?: {
    text_mode?: boolean;
    input_target?: string;
    asr_url?: string;
    asr_language?: string;
    asr_timeout?: number;
    min_hold_ms?: number;
    release_debounce_ms?: number;
    /** Where the sound comes from: the remote, or a device of Windows. */
    audio_source?: string;
    /** The name of the recording device of Windows. */
    audio_device?: string;
  };
  [key: string]: unknown;
}

export interface MappingAction {
  type: string;
  label?: string;
  keys?: string[];
  key?: string;
  text?: string;
  x?: number;
  y?: number;
  button?: string;
  delta?: number;
  args?: string[];
  cwd?: string;
  /** The place that is clicked before the keys are sent. */
  target_x?: number;
  target_y?: number;
  [key: string]: unknown;
}

export interface KeyBindings {
  button_bindings?: Record<string, MappingAction[]>;
  custom_presets?: Record<string, unknown>;
  [key: string]: unknown;
}

export interface WorkerStatus {
  bridge_alive?: boolean;
  audio_alive?: boolean;
  bridge_code?: number | null;
  audio_code?: number | null;
}

export interface AutostartState {
  enabled: boolean;
  command: string;
}

export interface LogEntry {
  name: string;
  lines: string[];
}

export interface AppState {
  config: AppConfig;
  bindings: KeyBindings;
  status: WorkerStatus;
  /** The battery of the remote and of the glasses, in percent. */
  battery?: { remote?: number | null; glasses?: number | null };
  /**
   * Whether the glasses answer over Bluetooth.  It is null when they
   * have not been asked yet.  The battery is another thing, and it can
   * be missing while the glasses are there.
   */
  glasses_bluetooth?: boolean | null;
  /** Whether the AI glasses are currently charging (E09 GET_BATTERY). */
  glasses_charging?: boolean | null;
  /** The network of the glasses, as the bridge told it. */
  glasses_wifi?: {
    /** Whether this machine is on the network of the glasses. */
    connected?: boolean;
    /** The name of the network. */
    ssid?: string;
    /** The card that is on it. */
    interface?: string;
    /** Whether the glasses answer over Bluetooth. */
    bluetooth_connected?: boolean;
    /** Whether BLE hold is active to keep the Wi-Fi AP awake. */
    ble_held?: boolean;
  };
  autostart: AutostartState;
  logs: LogEntry[];
  /** The profile that a key with the cycle action switches to now. */
  cycle_target?: string;
  /** The name that the user gave to a profile of their own. */
  preset_names?: Record<string, string>;
}

export interface DoctorItem {
  name: string;
  key: string;
  detail_key: string;
  hint_key: string;
  params: Record<string, unknown>;
  status: "ok" | "warn" | "fail";
  detail: string;
  hint: string;
  line: string;
}

export interface DoctorReport {
  items: DoctorItem[];
  ok: number;
  warn: number;
  fail: number;
  exit_code: number;
}

/** The error of the server, with the key of its words. */
export class ApiError extends Error {
  key: string;
  params: Record<string, string>;

  constructor(message: string, key = "", params: Record<string, string> = {}) {
    super(message);
    this.key = key;
    this.params = params;
  }
}

interface ApiEnvelope<T> {
  ok: boolean;
  data?: T;
  error?: string;
  /** The key of the words of the error, so they can be said in any language. */
  error_key?: string;
  params?: Record<string, string>;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const isLong =
    path.includes("/chat") ||
    path.includes("/voice") ||
    path.includes("/capture") ||
    path.includes("/wifi/connect") ||
    path.includes("/agent/test");
  const timeoutMs = isLong ? 190_000 : 15_000;
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  let response: Response;
  try {
    response = await fetch(path, {
      headers: { "Content-Type": "application/json" },
      signal: init?.signal ?? controller.signal,
      ...init,
    });
  } finally {
    window.clearTimeout(timer);
  }
  let payload: ApiEnvelope<T>;
  try {
    payload = (await response.json()) as ApiEnvelope<T>;
  } catch {
    // A server that answers with an error page is not a JSON answer.
    throw new Error(`HTTP ${response.status} ${response.statusText}`.trim());
  }
  if (!response.ok) {
    throw new ApiError(
      payload?.error ?? `HTTP ${response.status}`,
      payload?.error_key ?? "",
      payload?.params ?? {}
    );
  }
  if (!payload.ok) {
    throw new ApiError(
      payload.error ?? `HTTP ${response.status}`,
      payload.error_key ?? "",
      payload.params ?? {}
    );
  }
  return payload.data as T;
}

/**
 * The mock mode lets the interface be reviewed without the Python process.
 * It is switched on with ?mock=1 in the address, and it also takes over
 * when the local API cannot be reached.
 */
export const MOCK_MODE =
  typeof window !== "undefined" &&
  (new URLSearchParams(window.location.search).has("mock") ||
    window.location.protocol === "file:");

const MOCK_AUTOSTART_COMMAND =
  '"D:\\AI-Agent\\MiVibeRemote\\platforms\\windows\\.venv\\Scripts\\pythonw.exe" "D:\\AI-Agent\\MiVibeRemote\\platforms\\windows\\source\\standalone\\web_main.py" --minimized';

export interface KeyEvent {
  name: string;
  usage: string;
  at: string;
}

export interface CustomPreset {
  id: string;
  name: string;
}

/** The settings of the AI glasses of POC_028. */
export type GlassConfig = Record<string, unknown>;

export interface GlassConfigResponse {
  config: GlassConfig;
  captures_dir: string;
  available: boolean;
}

export interface GlassCapture {
  name: string;
  bytes?: number;
  modified?: number;
  width?: number;
  height?: number;
  /** The kind of the picture: ble, fullres, ocr, live or photo. */
  kind?: string;
  /** The time of the shot, told from the name of the picture. */
  taken_at?: string;
}

export interface GlassCapturesResponse {
  captures: GlassCapture[];
  captures_dir: string;
}

export interface GlassCapturesQuery {
  captures: GlassCapture[];
  total: number;
  shown: number;
  kinds: Record<string, number>;
  captures_dir: string;
}

export interface GlassCapturesDelete {
  deleted: string[];
  missing: string[];
}

/** The place a picture of the glasses was written to. */
export interface GlassPictureSaved {
  path: string;
}

/** What came of trying the program of the LLM of the glasses. */
export interface WifiCard {
  /** The name of the card. */
  name: string;
  /** Whether the card is on a network. */
  connected: boolean;
  /** The network the card is on. */
  ssid: string;
  /** The band of the network. */
  band: string;
  /** The channel of the network. */
  channel: number;
  /** The strength of the signal, in percent. */
  signal: number;
}

export interface GlassesWifiState {
  /** The card that the glasses are on. */
  interface: string;
  /** The network the card is on. */
  ssid: string;
  /** The address of the card. */
  ip: string;
  /** The address of the glasses' AP. */
  ap_host: string;
  /** Whether the card is on the glasses' network. */
  connected: boolean;
  /** Whether the glasses answer over Bluetooth. */
  bluetooth_connected?: boolean;
  /** Why the state could not be read. */
  error?: string;
}

export interface GlassWifiResult {
  /** The Wi-Fi of the glasses was opened. */
  ok: boolean;
  /** The network of the glasses. */
  ssid: string;
  /** The card that joined the network. */
  interface: string;
  /** The address of the glasses' web page. */
  host: string;
  /** Why it did not work. */
  error: string;
}

export interface WifiStatus {
  /** The cards of this machine. */
  cards: WifiCard[];
  /** The state of the Wi-Fi of the glasses. */
  glasses: GlassesWifiState;
  /** Whether the glasses are connected. */
  glasses_connected: boolean;
}

export interface GlassChatResult {
  /** What the agent said. */
  answer: string;
  /** The same words, under the other name. */
  text?: string;
  /** The picture that was put into the talk. */
  image?: string;
  /** The model that answered. */
  model?: string;
  /** Who answered. */
  source?: string;
  /** Whether the answer was spoken. */
  spoken?: boolean;
  /** How long it took. */
  elapsed_s?: number;
}

export interface TalkEntry {
  /** Who said it. */
  role: "user" | "assistant";
  /** The words. */
  text: string;
  /** The picture that was put into the talk. */
  image?: string;
  /** When it was said. */
  at?: string;
  /** Whether the answer was spoken. */
  spoken?: boolean;
  /** Unified channel tag (optional for legacy records). */
  mode?: "text" | "voice" | "live" | "vision" | "translate";
  /** How the turn was triggered. */
  trigger?: "manual" | "wakeword" | "remote";
  /** Model name if recorded. */
  model?: string;
  /** Estimated USD cost for the turn. */
  cost_usd?: number;
}

export interface GlassLiveStatus {
  ok: boolean;
  enabled: boolean;
  ws_url: string;
  ws_running: boolean;
  status: string;
  model?: string;
  mode?: string;
  wakeup_enabled: boolean;
  remote_voice_active?: boolean;
  remote_voice_source?: string;
  active_tool?: {
    name: string;
    status: string;
    query?: string;
    error?: string;
    at?: string;
  } | null;
  wake_phrases?: string[];
  mic_name?: string;
  mic_fallback?: boolean;
  api_key_configured?: boolean;
  voice_name?: string;
  vision_capture_mode?: string;
  output_gain?: number;
  wake_rms_threshold?: number;
  system_instruction?: string;
  last_error?: {
    code: string;
    message: string;
    at: string;
    /** The state of the glasses at the moment the error came. */
    state?: {
      battery?: number | null;
      bluetooth?: boolean;
      battery_cached?: boolean;
      wifi_connected?: boolean;
      wifi_interface?: string;
      ble_held?: boolean;
      battery_error?: string;
      wifi_error?: string;
    };
  } | null;
}

export interface GlassLiveUsage {
  ok: boolean;
  session_usd: number;
  daily_usd: number;
  daily_budget_usd: number;
  blocked: boolean;
  turns: number;
  images: number;
}

export interface GlassLiveTestResult {
  ok: boolean;
  model: string;
  latency_ms: number;
  error: string;
  code?: string;
}

export interface GlassLiveAudioDevice {
  name: string;
  is_glasses: boolean;
}

export interface GlassLiveAudioDevices {
  ok: boolean;
  inputs: GlassLiveAudioDevice[];
  outputs: GlassLiveAudioDevice[];
}

export interface GlassVoiceResult {
  /** Whether the voice of the glasses was taken. */
  ok: boolean;
  /** What was heard. */
  text: string;
  /** What the agent answered, when it was asked. */
  answer?: string;
  /** The reason, when there was no voice. */
  error?: string;
  /** How many Opus packets came from the glasses. */
  packet_count?: number;
  /** How long the voice was. */
  duration_s?: number;
  /** The file of the voice that was taken. */
  wav_path?: string;
}

export interface GlassTryResult {
  /** The thing worked. */
  ok: boolean;
  /** The name of the picture that was taken. */
  name: string;
  /** The answer of the agent. */
  answer: string;
  /** How long it took, in seconds. */
  seconds?: number;
  /** Why it did not work. */
  error: string;
}

export interface GlassAgentTest {
  cli: string;
  found: boolean;
  answer: string;
  seconds: number;
  model: string;
  error: string;
  /** The provider of the glasses. */
  provider?: string;
  /** Who answered: the program of the CLI, or the provider. */
  source?: string;
  /** True when the answer came from the API of a provider. */
  is_provider?: boolean;
}

/** A recording device of Windows. */
export interface VoiceDevice {
  index: number;
  name: string;
  /** The way of Windows that records it: WASAPI, WDM-KS, DirectSound or MME. */
  hostapi?: string;
}

export interface VoiceDevicesResponse {
  devices: VoiceDevice[];
  source: string;
  device: string;
}

/** The pictures of the program that the user can pick. */
export interface IconCandidates {
  candidates: string[];
  current: string;
}

/** The candidates of the picture, when there is no Python process. */
const ICON_CANDIDATES = ["pink", "orange", "silver", "brown", "yellow"];

/** One setting of the AI glasses, as the glasses describe it. */
export interface GlassFieldSpec {
  key: string;
  label_ja: string;
  label_zh: string;
  label_en: string;
  kind: "text" | "password" | "number" | "bool" | "enum" | "list" | "path";
  help_ja: string;
  help_zh: string;
  help_en: string;
  choices: string[];
  /** Where the choices come from: the machine decides them. */
  choices_from?: string;
  choice_labels_ja?: Record<string, string>;
  choice_labels_zh?: Record<string, string>;
  choice_labels_en?: Record<string, string>;
  minimum: number | null;
  maximum: number | null;
  step: number | null;
  unit: string;
  secret: boolean;
  readonly: boolean;
}

export interface GlassSchema {
  groups: string[];
  fields: Record<string, GlassFieldSpec[]>;
  /** "bridge" when the glasses answered, "local" when the copy was used. */
  source: string;
}

export type GlassSchemaResponse = GlassSchema;

export interface GlassInterfacesResponse {
  interfaces: string[];
}

/** An application that has a profile of its own. */
export interface PresetProcess {
  process: string;
  profile: string;
  name: string;
}

export interface PresetProcesses {
  processes: PresetProcess[];
  follow: boolean;
}

export interface PresetInfo {
  presets: string[];
  active: string;
  custom?: CustomPreset[];
  /** The name that every profile shows. */
  names?: Record<string, string>;
}

export interface ForegroundInfo {
  process: string;
  title: string;
  executable: string;
  profile: string | null;
  presets: string[];
}

/** The switch key setting of one profile. */
export interface SwitchTargetRow {
  preset: string;
  target: string;
  launch: boolean;
}

export const api = {
  presets: async (): Promise<PresetInfo> => {
    if (MOCK_MODE) {
      const { mockState } = await import("./mock");
      const state = mockState();
      return {
        presets: ["codex", "workbuddy", "wechat", "qianwen", "obsidian"],
        active: String(state.config.active_preset ?? "codex"),
        custom: [{ id: "obsidian", name: "Obsidian" }],
        names: { obsidian: "Obsidian" },
      };
    }
    return request<PresetInfo>("/api/presets");
  },
  activatePreset: async (preset: string, launch = false) => {
    if (MOCK_MODE) {
      const { mockState } = await import("./mock");
      const state = mockState();
      state.config.active_preset = preset;
      return { preset, presets: [], launched: launch ? "Obsidian.exe" : "" };
    }
    return request<{
      preset: string;
      presets: string[];
      launched?: string;
    }>("/api/preset/activate", {
      method: "POST",
      body: JSON.stringify({ preset, launch }),
    });
  },
  captureScreenPoint: async (timeout = 10, instruction = "") => {
    if (MOCK_MODE) {
      return {
        x: 1696,
        y: 975,
        captured: true,
        button: "right",
        window_class: "",
        window_title: "",
        window_process: "",
      };
    }
    return request<{
      x: number;
      y: number;
      captured: boolean;
      button?: string;
      /** The seconds that were left when the click came. */
      remaining?: number;
      /** The class of the window that was there. */
      window_class?: string;
      /** The title of the window that was there. */
      window_title?: string;
      /** The program of the window that was there. */
      window_process?: string;
    }>("/api/screen/capture", {
      method: "POST",
      body: JSON.stringify({ timeout, instruction }),
    });
  },
  refreshGlasses: async () => {
    // Ask the glasses for a fresh answer: the battery, the Bluetooth
    // and the network they are on.
    if (MOCK_MODE) {
      return {
        battery: 42,
        charging: false,
        bluetooth: true,
        wifi: { connected: false, ssid: "", interface: "" },
      };
    }
    return request<{
      battery: number | null;
      charging?: boolean | null;
      bluetooth: boolean;
      wifi: {
        connected?: boolean;
        ssid?: string;
        interface?: string;
        bluetooth_connected?: boolean;
      };
    }>("/api/glass/refresh", { method: "POST", body: "{}" });
  },
  showMarker: async (x: number, y: number) => {
    if (MOCK_MODE) {
      return { x, y, shown: true };
    }
    return request<{ x: number; y: number; shown: boolean }>(
      "/api/screen/marker",
      { method: "POST", body: JSON.stringify({ x, y }) }
    );
  },
  screenWindow: async (x: number, y: number) => {
    // The window that is at that place of the screen.  The click goes
    // to the window that is in front, so the window of the place is
    // looked up and remembered with the click.
    if (MOCK_MODE) {
      return { window_class: "", window_title: "", window_process: "" };
    }
    return request<{
      window_class: string;
      window_title: string;
      window_process: string;
    }>(
      "/api/screen/window",
      { method: "POST", body: JSON.stringify({ x, y }) }
    );
  },
  voiceDevices: async (): Promise<VoiceDevicesResponse> => {
    if (MOCK_MODE) {
      return { devices: [], source: "remote", device: "" };
    }
    return request<VoiceDevicesResponse>("/api/voice/devices");
  },
  iconCandidates: async (): Promise<IconCandidates> => {
    if (MOCK_MODE) {
      return { candidates: ICON_CANDIDATES, current: ICON_CANDIDATES[0] };
    }
    return request<IconCandidates>("/api/icon/candidates");
  },
  /** The picture of one candidate, as the address of the picture. */
  iconCandidateUrl: (name: string): string =>
    MOCK_MODE ? "" : `/api/icon/candidate/${encodeURIComponent(name)}`,
  chooseIcon: async (candidate: string): Promise<IconCandidates> => {
    if (MOCK_MODE) {
      return { candidates: ICON_CANDIDATES, current: candidate };
    }
    return request<IconCandidates>("/api/icon/choose", {
      method: "POST",
      body: JSON.stringify({ candidate }),
    });
  },
  switchTarget: async () => {
    if (MOCK_MODE) {
      return { target: "obsidian", launch: false, preset: "codex", presets: [] };
    }
    return request<{
      target: string;
      launch: boolean;
      preset?: string;
      presets?: SwitchTargetRow[];
    }>("/api/switch-target");
  },
  setSwitchTarget: async (target: string, launch: boolean, preset = "") => {
    if (MOCK_MODE) {
      return { target, launch, preset };
    }
    return request<{
      target: string;
      launch: boolean;
      preset?: string;
    }>("/api/switch-target", {
      method: "POST",
      body: JSON.stringify({ target, launch, preset }),
    });
  },
  lastKeys: async () => {
    if (MOCK_MODE) {
      return {
        keys: [
          { name: "up", usage: "0x0052", at: "21:04:12" },
          { name: "ok", usage: "0x0028", at: "21:04:09" },
          { name: "volume_up", usage: "0x0080", at: "21:04:05" },
        ],
      };
    }
    return request<{ keys: KeyEvent[] }>("/api/lastkeys");
  },
  presetProcesses: async (): Promise<PresetProcesses> => {
    if (MOCK_MODE) {
      return { processes: [], follow: false };
    }
    return request<PresetProcesses>("/api/preset/processes");
  },
  setPresetProcess: async (process: string, profile: string) => {
    if (MOCK_MODE) {
      return { processes: [] };
    }
    return request<{ processes: PresetProcess[] }>("/api/preset/processes", {
      method: "POST",
      body: JSON.stringify({ process, profile }),
    });
  },
  setFollowForeground: async (enabled: boolean) => {
    if (MOCK_MODE) {
      return { enabled, processes: [] };
    }
    return request<{ enabled: boolean; processes: PresetProcess[] }>(
      "/api/preset/follow",
      {
        method: "POST",
        body: JSON.stringify({ enabled }),
      }
    );
  },
  addForegroundProcess: async (profile: string) => {
    if (MOCK_MODE) {
      return { process: "app.exe", title: "", profile, processes: [] };
    }
    return request<{
      process: string;
      title: string;
      profile: string;
      processes: PresetProcess[];
    }>("/api/preset/follow-current", {
      method: "POST",
      body: JSON.stringify({ profile }),
    });
  },
  glassInterfaces: async (): Promise<GlassInterfacesResponse> => {
    if (MOCK_MODE) {
      return { interfaces: [] };
    }
    return request<GlassInterfacesResponse>("/api/glass/interfaces");
  },
  glassSchema: async (): Promise<GlassSchemaResponse> => {
    if (MOCK_MODE) {
      return { groups: [], fields: {}, source: "local" };
    }
    return request<GlassSchemaResponse>("/api/glass/schema");
  },
  glassConfig: async (): Promise<GlassConfigResponse> => {
    if (MOCK_MODE) {
      return { config: {}, captures_dir: "", available: false };
    }
    return request<GlassConfigResponse>("/api/glass/config");
  },
  saveGlassConfig: async (config: GlassConfig) => {
    if (MOCK_MODE) {
      return { config, available: false };
    }
    return request<{ config: GlassConfig; available: boolean }>(
      "/api/glass/config",
      { method: "POST", body: JSON.stringify({ config }) }
    );
  },
  glassCaptures: async (): Promise<GlassCapturesResponse> => {
    if (MOCK_MODE) {
      return { captures: [], captures_dir: "" };
    }
    return request<GlassCapturesResponse>("/api/glass/captures");
  },
  deleteGlassCapture: async (name: string) => {
    if (MOCK_MODE) {
      return { name, deleted: true };
    }
    return request<{ name: string; deleted: boolean }>(
      `/api/glass/captures/${encodeURIComponent(name)}`,
      { method: "DELETE" }
    );
  },
  queryGlassCaptures: async (query: {
    kind?: string;
    date_from?: string;
    date_to?: string;
    order?: string;
  }): Promise<GlassCapturesQuery> => {
    if (MOCK_MODE) {
      return {
        captures: [],
        total: 0,
        shown: 0,
        kinds: {},
        captures_dir: "",
      };
    }
    return request<GlassCapturesQuery>("/api/glass/captures/query", {
      method: "POST",
      body: JSON.stringify(query),
    });
  },
  deleteGlassCaptures: async (names: string[]): Promise<GlassCapturesDelete> => {
    if (MOCK_MODE) {
      return { deleted: [], missing: [] };
    }
    return request<GlassCapturesDelete>("/api/glass/captures/delete", {
      method: "POST",
      body: JSON.stringify({ names }),
    });
  },
  saveGlassPicture: async (name: string): Promise<GlassPictureSaved> => {
    if (MOCK_MODE) {
      return { path: "" };
    }
    return request<GlassPictureSaved>("/api/glass/captures/save", {
      method: "POST",
      body: JSON.stringify({ name }),
    });
  },
  /** Try one thing of the glasses, so the user can see that it works. */
  glassChat: async (
    message: string,
    image = "",
    speak = false
  ): Promise<GlassChatResult> => {
    // The talk with the agent.  The picture of the glasses can be put
    // into it, and the answer can be spoken.
    if (MOCK_MODE) {
      return {
        answer: "ミウミウです。",
        text: "ミウミウです。",
        image,
        model: "mock",
        source: "mock",
        spoken: speak,
      };
    }
    return request<GlassChatResult>("/api/glass/chat", {
      method: "POST",
      body: JSON.stringify({ message, image, speak }),
    });
  },
  /** The talk that was kept, so the screen can show it again. */
  glassChatHistory: async (): Promise<{ messages: TalkEntry[] }> => {
    if (MOCK_MODE) {
      return { messages: [] };
    }
    return request<{ messages: TalkEntry[] }>("/api/glass/chat/history");
  },
  /** Throw the kept talk away. */
  clearGlassChatHistory: async (): Promise<{ cleared: boolean }> => {
    if (MOCK_MODE) {
      return { cleared: true };
    }
    return request<{ cleared: boolean }>("/api/glass/chat/clear", {
      method: "POST",
      body: "{}",
    });
  },
  /** Append a Live/Wakeup/Vision turn into the unified chat history. */
  glassChatAppend: async (entry: TalkEntry): Promise<{ saved: boolean }> => {
    if (MOCK_MODE) {
      return { saved: true };
    }
    return request<{ saved: boolean }>("/api/glass/chat/append", {
      method: "POST",
      body: JSON.stringify(entry),
    });
  },
  /** Read Gemini Live sidecar and local Hi, MiuMiu wakeup state. */
  glassLiveStatus: async (): Promise<GlassLiveStatus> => {
    if (MOCK_MODE) {
      return {
        ok: true,
        enabled: true,
        ws_url: "ws://127.0.0.1:8766/live",
        ws_running: false,
        status: "idle",
        model: "gemini-live-1",
        wakeup_enabled: false,
        mic_name: "HS600-0A9F Hands-Free",
        mic_fallback: false,
        api_key_configured: true,
      };
    }
    return request<GlassLiveStatus>("/api/glass/live/status");
  },
  /** Read daily Gemini Live estimated usage and circuit-breaker state. */
  glassLiveUsage: async (): Promise<GlassLiveUsage> => {
    if (MOCK_MODE) {
      return {
        ok: true,
        session_usd: 0,
        daily_usd: 0.08,
        daily_budget_usd: 0.5,
        blocked: false,
        turns: 3,
        images: 1,
      };
    }
    return request<GlassLiveUsage>("/api/glass/live/usage");
  },
  /** Toggle local Hi, MiuMiu wakeup standby state. */
  glassLiveWakeup: async (enabled: boolean): Promise<GlassLiveStatus> => {
    if (MOCK_MODE) {
      return {
        ok: true,
        enabled: true,
        ws_url: "ws://127.0.0.1:8766/live",
        ws_running: false,
        status: enabled ? "wakeup" : "idle",
        wakeup_enabled: enabled,
      };
    }
    return request<GlassLiveStatus>("/api/glass/live/wakeup", {
      method: "POST",
      body: JSON.stringify({ enabled }),
    });
  },
  /** Probe Gemini Live WebSocket handshake to verify the configured API key. */
  glassLiveTest: async (): Promise<GlassLiveTestResult> => {
    if (MOCK_MODE) {
      return {
        ok: true,
        model: "gemini-live-1",
        latency_ms: 210,
        error: "",
        code: "ok",
      };
    }
    return request<GlassLiveTestResult>("/api/glass/live/test", {
      method: "POST",
      body: "{}",
    });
  },
  glassLiveAudioDevices: async (): Promise<GlassLiveAudioDevices> => {
    if (MOCK_MODE) {
      return {
        ok: true,
        inputs: [{ name: "耳机 (HS600-0A9F)", is_glasses: true }],
        outputs: [{ name: "耳机 (HS600-0A9F)", is_glasses: true }],
      };
    }
    return request<GlassLiveAudioDevices>("/api/glass/live/audio-devices");
  },
  glassLiveStart: async (trigger = "auto_connect") => {
    if (MOCK_MODE) {
      return { ok: true, started: true, status: "starting" };
    }
    return request<{ ok: boolean; started?: boolean; status?: string; error?: string }>(
      "/api/glass/live/start",
      { method: "POST", body: JSON.stringify({ trigger }) }
    );
  },
  glassLiveStop: async () => {
    if (MOCK_MODE) {
      return { ok: true, stopped: true, status: "idle" };
    }
    return request<{ ok: boolean; stopped?: boolean; status?: string; error?: string }>(
      "/api/glass/live/stop",
      { method: "POST", body: "{}" }
    );
  },
  glassLiveReconnect: async () => {
    if (MOCK_MODE) {
      return { ok: true, reconnecting: true, resumed: true };
    }
    return request<{ ok: boolean; reconnecting?: boolean; resumed?: boolean; error?: string }>(
      "/api/glass/live/reconnect",
      { method: "POST", body: "{}" }
    );
  },
  /** Take the voice of the glasses over BLE, and talk about it. */
  glassVoice: async (
    seconds = 6,
    chat = true,
    speak = false
  ): Promise<GlassVoiceResult> => {
    // The glasses send their microphone as Opus packets over BLE.  The
    // bridge of the glasses takes that voice and makes words of it.
    if (MOCK_MODE) {
      return {
        ok: true,
        text: "ミウミウです。",
        answer: "ミウミウです。",
        packet_count: 42,
        duration_s: 3.2,
      };
    }
    return request<GlassVoiceResult>("/api/glass/voice", {
      method: "POST",
      body: JSON.stringify({ seconds, chat, speak }),
    });
  },
  tryGlass: async (
    way: "ble" | "wifi" | "agent",
    question = ""
  ): Promise<GlassTryResult> => {
    if (MOCK_MODE) {
      return {
        ok: true,
        name: way === "wifi" ? "fullres_mock.jpg" : "ble_mock.jpg",
        answer: way === "agent" ? "ミウミウです。" : "",
        seconds: 1.2,
        error: "",
      };
    }
    const path =
      way === "agent"
        ? "/api/glass/agent/ask"
        : `/api/glass/capture/${way}`;
    return request<GlassTryResult>(path, {
      method: "POST",
      body: JSON.stringify(way === "agent" ? { question } : {}),
    });
  },
  /** Open the Wi-Fi of the glasses and join it. */
  connectGlassesWifi: async (): Promise<GlassWifiResult> => {
    if (MOCK_MODE) {
      return { ok: true, ssid: "DH-wI-7587", interface: "WLAN", host: "", error: "" };
    }
    return request<GlassWifiResult>("/api/glass/wifi/connect", {
      method: "POST",
      body: JSON.stringify({}),
    });
  },

  /** Leave the Wi-Fi of the glasses, and close it there. */
  disconnectGlassesWifi: async (): Promise<GlassWifiResult> => {
    if (MOCK_MODE) {
      return { ok: true, ssid: "", interface: "WLAN", host: "", error: "" };
    }
    return request<GlassWifiResult>("/api/glass/wifi/disconnect", {
      method: "POST",
      body: JSON.stringify({}),
    });
  },

  /**
   * The state of the Wi-Fi of the glasses and of this machine.
   *
   * `watch` says that the screen is open, so the bridge asks the
   * glasses again soon.  Without it the bridge waits for the sleep
   * time (half an hour), and the screen would say "not connected"
   * while the glasses are in fact there.
   *
   * `force` asks the glasses right away, and waits for the answer.
   */
  wifiStatus: async (options?: { watch?: boolean; force?: boolean }) => {
    const query: string[] = [];
    if (options?.watch) query.push("watch=1");
    if (options?.force) query.push("force=1");
    const suffix = query.length > 0 ? `?${query.join("&")}` : "";
    if (MOCK_MODE) {
      return {
        cards: [],
        glasses: {
          interface: "WLAN",
          ssid: "",
          ip: "",
          ap_host: "",
          connected: false,
        },
        glasses_connected: false,
      };
    }
    return request<WifiStatus>(`/api/wifi/status${suffix}`);
  },
  testGlassAgent: async (): Promise<GlassAgentTest> => {    if (MOCK_MODE) {
      return {
        cli: "",
        found: false,
        answer: "",
        seconds: 0,
        model: "",
        error: "",
      };
    }
    return request<GlassAgentTest>("/api/glass/agent/test", {
      method: "POST",
      body: "{}",
    });
  },
  clearLog: async (name: string) => {
    if (MOCK_MODE) {
      return { name, cleared: true };
    }
    return request<{ name: string; cleared: boolean }>("/api/logs/empty", {
      method: "POST",
      body: JSON.stringify({ name }),
    });
  },
  createPreset: async (name: string) => {
    if (MOCK_MODE) {
      return { id: `custom_${name}`, name, presets: [] };
    }
    return request<{ id: string; name: string; presets: CustomPreset[] }>(
      "/api/preset/create",
      { method: "POST", body: JSON.stringify({ name }) }
    );
  },
  renamePreset: async (preset: string, name: string) => {
    if (MOCK_MODE) {
      return { id: preset, name, presets: [] };
    }
    return request<{ id: string; name: string; presets: CustomPreset[] }>(
      "/api/preset/rename",
      { method: "POST", body: JSON.stringify({ preset, name }) }
    );
  },
  clearPresetKeys: async (preset: string): Promise<{ id: string }> => {
    if (MOCK_MODE) {
      return { id: preset };
    }
    return request<{ id: string }>("/api/preset/clear-keys", {
      method: "POST",
      body: JSON.stringify({ preset }),
    });
  },
  savePresetsAsDefaults: async (): Promise<{ presets: string[]; count: number }> => {
    if (MOCK_MODE) {
      return { presets: [], count: 0 };
    }
    return request<{ presets: string[]; count: number }>(
      "/api/preset/save-defaults",
      { method: "POST", body: JSON.stringify({}) }
    );
  },
  deletePreset: async (preset: string) => {
    if (MOCK_MODE) {
      return { id: preset, presets: [] };
    }
    return request<{ id: string; presets: CustomPreset[] }>(
      "/api/preset/delete",
      { method: "POST", body: JSON.stringify({ preset }) }
    );
  },
  deleteAllPresets: async (): Promise<{ presets: string[]; custom: CustomPreset[]; count: number }> => {
    if (MOCK_MODE) {
      return { presets: [], custom: [], count: 0 };
    }
    return request<{ presets: string[]; custom: CustomPreset[]; count: number }>(
      "/api/preset/delete-all",
      { method: "POST", body: JSON.stringify({}) }
    );
  },
  restoreDefaultPresets: async (): Promise<{ presets: string[]; active: string; count: number }> => {
    if (MOCK_MODE) {
      return { presets: ["obsidian", "music", "ie"], active: "obsidian", count: 3 };
    }
    return request<{ presets: string[]; active: string; count: number }>(
      "/api/preset/restore-defaults",
      { method: "POST", body: JSON.stringify({}) }
    );
  },
  foreground: async (): Promise<ForegroundInfo> => {
    if (MOCK_MODE) {
      return {
        process: "Obsidian.exe",
        title: "MyVibeRemote 実装計画 — Obsidian Vault",
        executable: "C:\\Program Files\\Obsidian\\Obsidian.exe",
        profile: "obsidian",
        presets: ["codex", "workbuddy", "wechat", "qianwen", "obsidian"],
      };
    }
    return request<ForegroundInfo>("/api/foreground");
  },
  state: async (): Promise<AppState> =>
    MOCK_MODE ? (await import("./mock")).mockState() : request<AppState>("/api/state"),
  openBluetoothSettings: async (): Promise<{ opened: boolean }> =>
    MOCK_MODE
      ? { opened: false }
      : request<{ opened: boolean }>("/api/system/bluetooth-settings", {
          method: "POST",
          body: "{}",
        }),
  pickFolder: async (): Promise<{ path: string }> => {
    if (MOCK_MODE) {
      return { path: "" };
    }
    return request<{ path: string }>("/api/app/pick-folder", {
      method: "POST",
      body: "{}",
    });
  },
  doctor: async (refresh = false): Promise<DoctorReport> =>
    MOCK_MODE
      ? (await import("./mock")).mockDoctor()
      : request<DoctorReport>(`/api/doctor${refresh ? "?refresh=1" : ""}`),
  saveConfig: async (config: AppConfig) => {
    if (MOCK_MODE) {
      const { mockState } = await import("./mock");
      const state = mockState();
      state.config = { ...state.config, ...config };
      return { config: state.config };
    }
    return request<{ config: AppConfig }>("/api/config", {
      method: "POST",
      body: JSON.stringify({ config }),
    });
  },
  saveBindings: async (bindings: KeyBindings) => {
    if (MOCK_MODE) {
      return { bindings };
    }
    return request<{ bindings: KeyBindings; bridge_pid?: number | null }>(
      "/api/bindings",
      {
        method: "POST",
        body: JSON.stringify({ bindings }),
      }
    );
  },
  testAction: async (button: string) => {
    if (MOCK_MODE) {
      const { mockActionSummary, mockState } = await import("./mock");
      const state = mockState();
      const actions = state.bindings.button_bindings?.[button];
      return {
        summary: mockActionSummary(actions),
        action: (actions?.[0] ?? {}) as MappingAction,
        path: "",
      };
    }
    return request<{
      summary: string;
      /** What the key does.  The screen says it in its own language. */
      action?: MappingAction;
      /** The program, when the key opens one. */
      path?: string;
    }>("/api/action/test", {
      method: "POST",
      body: JSON.stringify({ button }),
    });
  },
  pickFile: async () => {
    if (MOCK_MODE) {
      return { path: "C:\\Program Files\\Obsidian\\Obsidian.exe" };
    }
    return request<{ path: string }>("/api/app/pick", {
      method: "POST",
      body: JSON.stringify({}),
    });
  },
  setAutostart: async (enabled: boolean) => {
    if (MOCK_MODE) {
      return { enabled, command: MOCK_AUTOSTART_COMMAND };
    }
    return request<AutostartState>("/api/autostart", {
      method: "POST",
      body: JSON.stringify({ enabled }),
    });
  },
  restartBridge: async () => {
    if (MOCK_MODE) {
      return { pid: 0 };
    }
    return request<{ pid: number }>("/api/bridge/restart", {
      method: "POST",
      body: JSON.stringify({}),
    });
  },
  resetSystem: async () => {
    if (MOCK_MODE) {
      return {
        ok: true,
        audio_pid: 0,
        bridge_pid: 0,
        glasses_ok: true,
        settings_preserved: true,
      };
    }
    return request<{
      ok: boolean;
      audio_pid: number;
      bridge_pid: number;
      glasses_ok: boolean;
      settings_preserved: boolean;
    }>("/api/system/reset", {
      method: "POST",
      body: JSON.stringify({}),
    });
  },
};
