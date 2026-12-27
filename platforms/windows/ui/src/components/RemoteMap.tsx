import type { MappingAction } from "../api/client";

export interface RemoteButton {
  id: string;
  label: string;
  usage: string;
}

export const REMOTE_BUTTONS: RemoteButton[] = [
  { id: "power", label: "電源", usage: "0x0066" },
  { id: "up", label: "上", usage: "0x0052" },
  { id: "down", label: "下", usage: "0x0051" },
  { id: "left", label: "左", usage: "0x0050" },
  { id: "right", label: "右", usage: "0x004F" },
  { id: "ok", label: "OK", usage: "0x0028" },
  { id: "menu", label: "メニュー", usage: "0x0065" },
  { id: "back", label: "戻る", usage: "0x00F1" },
  { id: "home", label: "ホーム", usage: "0x004A" },
  { id: "volume_up", label: "音量＋", usage: "0x0080" },
  { id: "volume_down", label: "音量－", usage: "0x0081" },
  { id: "mic", label: "マイク", usage: "0x3E" },
];

const BODY_EDGE = "rgba(148,170,200,0.22)";
const KEY = "#1d2634";
const KEY_EDGE = "rgba(148,170,200,0.18)";
const KEY_LABEL = "#8d9bb0";
const SELECTED = "#f0a35e";

function keyColor(selected: boolean, assigned: boolean): string {
  if (selected) return SELECTED;
  if (assigned) return "#2b3a4d";
  return KEY;
}

function labelColor(selected: boolean): string {
  return selected ? "#1a1206" : KEY_LABEL;
}

interface RemoteProps {
  selected: string;
  bindings: Record<string, MappingAction[]>;
  onSelect: (button: string) => void;
}

/**
 * The remote drawn as a line diagram.  Every key shows whether it carries
 * an assignment, so the mapping is readable at a glance.
 */
export function RemoteMap({ selected, bindings, onSelect }: RemoteProps) {
  const isAssigned = (id: string) => (bindings[id]?.length ?? 0) > 0;

  const key = (
    id: string,
    x: number,
    y: number,
    width: number,
    height: number,
    radius: number,
    label: string
  ) => {
    const active = selected === id;
    return (
      <g
        key={id}
        className={`remote__key${active ? " remote__key--selected" : ""}`}
        onClick={() => onSelect(id)}
      >
        <rect
          x={x}
          y={y}
          width={width}
          height={height}
          rx={radius}
          fill={keyColor(active, isAssigned(id))}
          stroke={active ? SELECTED : KEY_EDGE}
          strokeWidth={active ? 1.6 : 1}
        />
        <text
          x={x + width / 2}
          y={y + height / 2 + 4}
          textAnchor="middle"
          fontSize={label.length > 3 ? 9 : 11}
          fontFamily="var(--font-mono)"
          fill={labelColor(active)}
        >
          {label}
        </text>
      </g>
    );
  };

  return (
    <svg className="remote__svg" viewBox="0 0 220 420" role="img" aria-label="remote">
      <defs>
        <linearGradient id="body" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#1a212d" />
          <stop offset="100%" stopColor="#0e131b" />
        </linearGradient>
      </defs>

      <rect
        x={8}
        y={8}
        width={204}
        height={404}
        rx={78}
        fill="url(#body)"
        stroke={BODY_EDGE}
        strokeWidth={1.2}
      />

      {key("power", 84, 26, 52, 26, 13, "⏻")}
      {key("home", 84, 62, 52, 24, 12, "⌂")}
      {key("back", 84, 94, 52, 24, 12, "↩")}

      <g>
        <circle
          cx={110}
          cy={182}
          r={62}
          fill="#141a24"
          stroke={KEY_EDGE}
          strokeWidth={1}
        />
        {key("up", 92, 128, 36, 30, 10, "▲")}
        {key("down", 92, 216, 36, 30, 10, "▼")}
        {key("left", 38, 167, 30, 36, 10, "◀")}
        {key("right", 152, 167, 30, 36, 10, "▶")}
        {key("ok", 90, 162, 40, 40, 20, "OK")}
      </g>

      {key("menu", 84, 268, 52, 26, 13, "☰")}

      {key("volume_up", 60, 312, 38, 26, 13, "＋")}
      {key("volume_down", 60, 344, 38, 26, 13, "－")}
      {key("mic", 122, 328, 38, 26, 13, "🎙")}
    </svg>
  );
}
