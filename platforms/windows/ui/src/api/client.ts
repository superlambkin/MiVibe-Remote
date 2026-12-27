export interface AppConfig {
  version?: string;
  address?: string;
  gain_db?: number;
  active_preset?: string;
  raw_mapping_enabled?: boolean;
  voice_shortcut_enabled?: boolean;
  voice_trigger_mode?: string;
  voice_hotkey?: string;
  voice?: {
    text_mode?: boolean;
    asr_url?: string;
    asr_language?: string;
    asr_timeout?: number;
    min_hold_ms?: number;
    release_debounce_ms?: number;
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
  autostart: AutostartState;
  logs: LogEntry[];
}

export interface DoctorItem {
  name: string;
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

interface ApiEnvelope<T> {
  ok: boolean;
  data?: T;
  error?: string;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  const payload = (await response.json()) as ApiEnvelope<T>;
  if (!payload.ok) {
    throw new Error(payload.error ?? `HTTP ${response.status}`);
  }
  return payload.data as T;
}

export const api = {
  state: () => request<AppState>("/api/state"),
  doctor: () => request<DoctorReport>("/api/doctor"),
  saveConfig: (config: AppConfig) =>
    request<{ config: AppConfig }>("/api/config", {
      method: "POST",
      body: JSON.stringify({ config }),
    }),
  saveBindings: (bindings: KeyBindings) =>
    request<{ bindings: KeyBindings }>("/api/bindings", {
      method: "POST",
      body: JSON.stringify({ bindings }),
    }),
  testAction: (button: string) =>
    request<{ summary: string }>("/api/action/test", {
      method: "POST",
      body: JSON.stringify({ button }),
    }),
  pickFile: () =>
    request<{ path: string }>("/api/app/pick", {
      method: "POST",
      body: JSON.stringify({}),
    }),
  setAutostart: (enabled: boolean) =>
    request<AutostartState>("/api/autostart", {
      method: "POST",
      body: JSON.stringify({ enabled }),
    }),
  restartBridge: () =>
    request<{ pid: number }>("/api/bridge/restart", {
      method: "POST",
      body: JSON.stringify({}),
    }),
};
