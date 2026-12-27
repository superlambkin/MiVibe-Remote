import type {
  AppConfig,
  AppState,
  DoctorReport,
  KeyBindings,
  MappingAction,
} from "./client";

/** Realistic sample data so the interface can be reviewed without a device. */

const SAMPLE_CONFIG: AppConfig = {
  version: "0.1.21",
  address: "E8:55:40:F7:A2:7B",
  gain_db: 10,
  active_preset: "obsidian",
  raw_mapping_enabled: true,
  voice_shortcut_enabled: true,
  voice_trigger_mode: "hold",
  voice_hotkey: "rightalt",
  voice: {
    text_mode: true,
    asr_url: "http://127.0.0.1:9000/asr",
    asr_language: "ja",
    asr_timeout: 30,
    min_hold_ms: 1000,
    release_debounce_ms: 250,
  },
};

const SAMPLE_BINDINGS: KeyBindings = {
  mapping_schema_version: 3,
  button_bindings: {
    power: [
      {
        type: "command",
        args: ["C:\\Program Files\\Obsidian\\Obsidian.exe"],
        cwd: "C:\\Program Files\\Obsidian",
        label: "Obsidian.exe",
      },
    ],
    right: [{ type: "click", x: 1696, y: 975, button: "left", label: "点击 OK" }],
    left: [{ type: "click", x: 1717, y: 975, button: "left", label: "点击 NG" }],
    up: [{ type: "click", x: 1890, y: 470, button: "left", label: "点击 上一条" }],
    down: [
      { type: "click", x: 1890, y: 542, button: "left", label: "点击 下一条" },
    ],
    ok: [{ type: "hotkey", keys: ["ctrl", "enter"], label: "发送" }],
    menu: [{ type: "hotkey", keys: ["ctrl", ","], label: "Obsidian 设置" }],
    back: [{ type: "hotkey", keys: ["backspace"], hold_ms: 20 }],
    volume_up: [{ type: "hotkey", keys: ["volume_up"] }],
    volume_down: [{ type: "hotkey", keys: ["volume_down"] }],
    mic: [{ type: "hotkey", keys: ["rightalt"], label: "语音输入" }],
    home: [],
    tv: [{ type: "preset_cycle", label: "循环切换预设" }],
  },
};

const SAMPLE_LOGS = [
  "--- bridge start 2026-12-28 09:12:04 ---",
  "XIAOMI DEVICE AUTO name=小米蓝牙语音遥控器 address=E8:55:40:F7:A2:7B filter=e85540f7a27b",
  "XIAOMI SPECIAL KEYS READY mapping=configurable repeat=back,volume suppress_original=device-correlated",
  "XIAOMI HID TAP ATTACHED pid=3656 io_verified=true forwarded_usages=13 mapping=configurable",
  "ATVV DISCOVERED",
  "READY remote=小米蓝牙语音遥控器 audio_router=127.0.0.1:31680 rate=48000",
  "TX GET_CAPS: 0a-01-00-00-03-03 status=0",
  "CAPS version=1.0 codec=0x02 sample_rate=16000 frame_size=120",
  "XIAOMI HID DIRECT key=up usage=0x0052 mapped=true",
  "XIAOMI MAPPING DONE key=up action=click keys=click:1890,470:left injection=-",
  "XIAOMI VOICE typed chars=7",
  "MIC OFF session=81 frames=750 total_frames=1290 audio_ms=9000 peak=8121 rms=455.5",
].map((line) => `2026-12-28 09:12:${String(4 + Math.floor(Math.random() * 50)).padStart(2, "0")} ${line}`);

const SAMPLE_DOCTOR: DoctorReport = {
  items: [
    {
      name: "Bluetooth アダプタ",
      key: "bluetooth",
      detail_key: "doctor.detail.bluetooth.on",
      hint_key: "doctor.hint.bluetooth.service",
      params: { state: "ON" },
      status: "ok",
      detail: "Bluetooth ラジオは ON です",
      hint: "",
      line: "",
    },
    {
      name: "リモコンのペアリング",
      key: "pairing",
      detail_key: "doctor.detail.pairing.ok",
      hint_key: "doctor.hint.pairing.settings",
      params: { address: "E8:55:40:F7:A2:7B", device: "小米蓝牙语音遥控器" },
      status: "ok",
      detail: "E8:55:40:F7:A2:7B はペアリング済み（小米蓝牙语音遥控器）",
      hint: "",
      line: "",
    },
    {
      name: "ATVV 到達",
      key: "atvv",
      detail_key: "doctor.detail.atvv.ok",
      hint_key: "doctor.hint.atvv.power",
      params: {},
      status: "ok",
      detail: "ATVV サービスに到達しました",
      hint: "",
      line: "",
    },
    {
      name: "MyWhisperServer",
      key: "asr",
      detail_key: "doctor.detail.asr.ok",
      hint_key: "doctor.hint.asr.log",
      params: { url: "http://127.0.0.1:9000/health" },
      status: "ok",
      detail: "ASR は応答しています（http://127.0.0.1:9000/health）",
      hint: "",
      line: "",
    },
    {
      name: "注入権限",
      key: "privilege",
      detail_key: "doctor.detail.privilege.normal",
      hint_key: "doctor.hint.privilege.admin",
      params: {},
      status: "warn",
      detail: "一般権限で実行されています",
      hint: "mivibe.bat admin で管理者起動すると UAC を 1 回で済みます",
      line: "",
    },
    {
      name: "設定妥当性",
      key: "config",
      detail_key: "doctor.detail.config.summary",
      hint_key: "doctor.hint.config.defaults",
      params: { address: "E8:55:40:F7:A2:7B" },
      status: "ok",
      detail:
        "address=E8:55:40:F7:A2:7B text_mode=True asr=http://127.0.0.1:9000/asr language=ja min_hold_ms=1000",
      hint: "",
      line: "",
    },
  ],
  ok: 5,
  warn: 1,
  fail: 0,
  exit_code: 0,
};

export const MOCK_STATE: AppState = {
  config: SAMPLE_CONFIG,
  bindings: SAMPLE_BINDINGS,
  status: { bridge_alive: true, audio_alive: true },
  autostart: {
    enabled: true,
    command:
      '"D:\\AI-Agent\\MiVibeRemote\\platforms\\windows\\.venv\\Scripts\\pythonw.exe" "D:\\AI-Agent\\MiVibeRemote\\platforms\\windows\\source\\standalone\\web_main.py" --minimized',
  },
  logs: [{ name: "bridge.log", lines: SAMPLE_LOGS }],
};

export function mockState(): AppState {
  return structuredClone(MOCK_STATE);
}

export function mockDoctor(): DoctorReport {
  return structuredClone(SAMPLE_DOCTOR);
}

export function mockActionSummary(actions: MappingAction[] | undefined): string {
  const action = actions?.[0];
  if (!action) return "未设置";
  switch (action.type) {
    case "hotkey":
      return (action.keys ?? []).join(" + ").toUpperCase();
    case "click":
      return `(${action.x ?? 0}, ${action.y ?? 0})`;
    case "command":
      return action.label ?? "启动程序";
    case "text":
      return `输入文本：${action.text ?? ""}`;
    default:
      return action.type;
  }
}
