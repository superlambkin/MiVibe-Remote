import type { MappingAction } from "../api/client";

export interface RemoteButton {
  id: string;
  label: string;
  usage: string;
}

export const REMOTE_BUTTONS: RemoteButton[] = [
  { id: "power", label: "電源", usage: "0x0066" },
  { id: "mic", label: "マイク", usage: "0x3E" },
  { id: "up", label: "上", usage: "0x0052" },
  { id: "down", label: "下", usage: "0x0051" },
  { id: "left", label: "左", usage: "0x0050" },
  { id: "right", label: "右", usage: "0x004F" },
  { id: "ok", label: "OK", usage: "0x0028" },
  { id: "back", label: "戻る", usage: "0x00F1" },
  { id: "home", label: "ホーム", usage: "0x004A" },
  { id: "volume_up", label: "音量＋", usage: "0x0080" },
  { id: "volume_down", label: "音量－", usage: "0x0081" },
  { id: "menu", label: "メニュー", usage: "0x0065" },
  { id: "tv", label: "TV", usage: "0x0035" },
];

interface RemoteProps {
  selected: string;
  bindings: Record<string, MappingAction[]>;
  onSelect: (button: string) => void;
}

/**
 * The remote drawn after the aluminium device.
 *
 * The keys are round: two round keys on top, the large circular dial with
 * its four arrows and a round key in the middle, then two columns of round
 * keys, and the maker marks below them.
 */
export function RemoteMap({ selected, bindings, onSelect }: RemoteProps) {
  const isAssigned = (id: string) => (bindings[id]?.length ?? 0) > 0;

  const roundKey = (
    id: string,
    cx: number,
    cy: number,
    radius: number,
    glyph: string,
    fontSize = 16
  ) => {
    const active = selected === id;
    const assigned = isAssigned(id);
    return (
      <g
        key={id}
        className={`remote__key${active ? " remote__key--selected" : ""}`}
        role="button"
        tabIndex={0}
        aria-label={id}
        aria-pressed={active}
        onClick={() => onSelect(id)}
        onKeyDown={(event) => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            onSelect(id);
          }
        }}
      >
        <circle
          cx={cx}
          cy={cy}
          r={radius}
          fill={active ? "var(--amber)" : "var(--remote-key)"}
          stroke={active ? "var(--amber)" : "var(--remote-key-edge)"}
          strokeWidth={active ? 1.8 : 1}
        />
        <text
          x={cx}
          y={cy + fontSize * 0.36}
          textAnchor="middle"
          fontSize={fontSize}
          fontFamily="var(--font-body)"
          fill={active ? "#1a1206" : "var(--remote-label)"}
        >
          {glyph}
        </text>
        {assigned && !active ? (
          <circle
            cx={cx + radius * 0.66}
            cy={cy - radius * 0.66}
            r={3.2}
            fill="var(--amber)"
          />
        ) : null}
      </g>
    );
  };

  const dialArrow = (id: string, x: number, y: number, glyph: string) => {
    const active = selected === id;
    return (
      <g
        key={id}
        className={`remote__key${active ? " remote__key--selected" : ""}`}
        role="button"
        tabIndex={0}
        aria-label={id}
        aria-pressed={active}
        onClick={() => onSelect(id)}
        onKeyDown={(event) => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            onSelect(id);
          }
        }}
      >
        <circle
          cx={x}
          cy={y}
          r={14}
          fill="transparent"
          stroke={active ? "var(--amber)" : "transparent"}
          strokeWidth={1.4}
        />
        <text
          x={x}
          y={y + 4}
          textAnchor="middle"
          fontSize={11}
          fill={active ? "var(--amber)" : "rgba(200,214,232,0.5)"}
        >
          {glyph}
        </text>
      </g>
    );
  };

  return (
    <svg
      className="remote__svg"
      viewBox="0 0 300 640"
      role="img"
      aria-label="remote"
    >
      <defs>
        <linearGradient id="remoteBody" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0%" stopColor="var(--remote-body-a)" />
          <stop offset="42%" stopColor="var(--remote-body-b)" />
          <stop offset="100%" stopColor="var(--remote-body-a)" />
        </linearGradient>
        <linearGradient id="remoteDial" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#2b3442" />
          <stop offset="100%" stopColor="#0b1017" />
        </linearGradient>
        <filter id="remoteShadow" x="-40%" y="-10%" width="180%" height="130%">
          <feDropShadow
            dx="0"
            dy="16"
            stdDeviation="18"
            floodColor="#000"
            floodOpacity="0.45"
          />
        </filter>
      </defs>

      <g filter="url(#remoteShadow)">
        <rect
          x={44}
          y={8}
          width={212}
          height={624}
          rx={34}
          fill="url(#remoteBody)"
          stroke="var(--remote-body-edge)"
          strokeWidth={1.2}
        />
      </g>

      {/* the two round keys on top */}
      {roundKey("power", 110, 58, 23, "⏻", 16)}
      {roundKey("mic", 190, 58, 23, "◉", 15)}

      {/* the circular dial with its four arrows */}
      <circle
        cx={150}
        cy={172}
        r={76}
        fill="url(#remoteDial)"
        stroke="var(--remote-dial-edge)"
        strokeWidth={1}
      />
      {dialArrow("up", 150, 108, "▲")}
      {dialArrow("down", 150, 236, "▼")}
      {dialArrow("left", 86, 172, "◀")}
      {dialArrow("right", 214, 172, "▶")}
      <g
        className={`remote__key${
          selected === "ok" ? " remote__key--selected" : ""
        }`}
        role="button"
        tabIndex={0}
        aria-label="ok"
        aria-pressed={selected === "ok"}
        onClick={() => onSelect("ok")}
        onKeyDown={(event) => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            onSelect("ok");
          }
        }}
      >
        <circle
          cx={150}
          cy={172}
          r={38}
          fill={selected === "ok" ? "var(--amber)" : "#1b2330"}
          stroke={selected === "ok" ? "var(--amber)" : "var(--remote-dial-edge)"}
          strokeWidth={selected === "ok" ? 1.8 : 1}
        />
        <text
          x={150}
          y={177}
          textAnchor="middle"
          fontSize={14}
          fontFamily="var(--font-display)"
          fill={selected === "ok" ? "#1a1206" : "rgba(200,214,232,0.75)"}
        >
          OK
        </text>
      </g>

      {/* two columns of round keys */}
      {roundKey("back", 108, 300, 25, "‹", 18)}
      {roundKey("home", 108, 366, 25, "⌂", 16)}
      {roundKey("menu", 108, 432, 25, "☰", 15)}
      {roundKey("volume_up", 192, 300, 25, "+", 18)}
      {roundKey("volume_down", 192, 366, 25, "−", 18)}
      {roundKey("tv", 192, 432, 25, "TV", 11)}

      {/* the maker marks */}
      <g opacity={0.4}>
        <rect
          x={142}
          y={502}
          width={16}
          height={16}
          rx={3}
          fill="none"
          stroke="var(--remote-label)"
          strokeWidth={1.2}
        />
        <path
          d="M147 505 q4 3 0 7 M153 505 q-4 3 0 7"
          stroke="var(--remote-label)"
          strokeWidth={1.2}
          fill="none"
        />
      </g>
      <text
        x={150}
        y={580}
        textAnchor="middle"
        fontSize={24}
        letterSpacing={4}
        fontFamily="var(--font-display)"
        fill="var(--remote-label)"
        opacity={0.85}
      >
        xiaomi
      </text>
    </svg>
  );
}
