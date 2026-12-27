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
 * Every key is a flattened oval, the dial is a wide ellipse with a smaller
 * ellipse in the middle, and the volume rocker is one tall oval split in
 * two.  The proportions follow the device: two oval keys on top, the dial,
 * then a two column grid where the right column holds the volume rocker
 * and the TV key.
 */
export function RemoteMap({ selected, bindings, onSelect }: RemoteProps) {
  const isAssigned = (id: string) => (bindings[id]?.length ?? 0) > 0;

  const ovalKey = (
    id: string,
    cx: number,
    cy: number,
    rx: number,
    ry: number,
    glyph: string,
    fontSize = 15
  ) => {
    const active = selected === id;
    const assigned = isAssigned(id);
    return (
      <g
        key={id}
        className={`remote__key${active ? " remote__key--selected" : ""}`}
        onClick={() => onSelect(id)}
      >
        <ellipse
          cx={cx}
          cy={cy}
          rx={rx}
          ry={ry}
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
            cx={cx + rx * 0.66}
            cy={cy - ry * 0.62}
            r={3.2}
            fill="var(--amber)"
          />
        ) : null}
      </g>
    );
  };

  const dialArrow = (
    id: string,
    x: number,
    y: number,
    glyph: string
  ) => {
    const active = selected === id;
    return (
      <g
        key={id}
        className={`remote__key${active ? " remote__key--selected" : ""}`}
        onClick={() => onSelect(id)}
      >
        <circle
          cx={x}
          cy={y}
          r={13}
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

  const volumeRocker = () => {
    const activeUp = selected === "volume_up";
    const activeDown = selected === "volume_down";
    const active = activeUp || activeDown;
    return (
      <g className="remote__key">
        <ellipse
          cx={205}
          cy={322}
          rx={35}
          ry={65}
          fill="var(--remote-dial)"
          stroke={active ? "var(--amber)" : "var(--remote-dial-edge)"}
          strokeWidth={active ? 1.8 : 1}
        />
        <line
          x1={174}
          y1={322}
          x2={236}
          y2={322}
          stroke="rgba(200,214,232,0.22)"
          strokeWidth={1}
        />
        <text
          x={205}
          y={299}
          textAnchor="middle"
          fontSize={17}
          fill={activeUp ? "var(--amber)" : "rgba(200,214,232,0.62)"}
          onClick={(event) => {
            event.stopPropagation();
            onSelect("volume_up");
          }}
        >
          +
        </text>
        <text
          x={205}
          y={357}
          textAnchor="middle"
          fontSize={17}
          fill={activeDown ? "var(--amber)" : "rgba(200,214,232,0.62)"}
          onClick={(event) => {
            event.stopPropagation();
            onSelect("volume_down");
          }}
        >
          −
        </text>
      </g>
    );
  };

  return (
    <svg
      className="remote__svg"
      viewBox="0 0 300 690"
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
          x={26}
          y={8}
          width={248}
          height={672}
          rx={112}
          fill="url(#remoteBody)"
          stroke="var(--remote-body-edge)"
          strokeWidth={1.2}
        />
      </g>

      {/* the two oval keys on top */}
      {ovalKey("power", 100, 62, 38, 19, "⏻", 16)}
      {ovalKey("mic", 200, 62, 38, 19, "◉", 15)}

      {/* the wide dial with its four arrows */}
      <ellipse
        cx={150}
        cy={176}
        rx={116}
        ry={50}
        fill="url(#remoteDial)"
        stroke="var(--remote-dial-edge)"
        strokeWidth={1}
      />
      {dialArrow("up", 150, 142, "▲")}
      {dialArrow("down", 150, 210, "▼")}
      {dialArrow("left", 52, 190, "◀")}
      {dialArrow("right", 248, 190, "▶")}
      <g
        className={`remote__key${
          selected === "ok" ? " remote__key--selected" : ""
        }`}
        onClick={() => onSelect("ok")}
      >
        <ellipse
          cx={150}
          cy={176}
          rx={66}
          ry={27}
          fill={selected === "ok" ? "var(--amber)" : "#1b2330"}
          stroke={selected === "ok" ? "var(--amber)" : "var(--remote-dial-edge)"}
          strokeWidth={selected === "ok" ? 1.8 : 1}
        />
        <text
          x={150}
          y={181}
          textAnchor="middle"
          fontSize={13}
          fontFamily="var(--font-display)"
          fill={selected === "ok" ? "#1a1206" : "rgba(200,214,232,0.75)"}
        >
          OK
        </text>
      </g>

      {/* the two column grid: back / home / menu and the volume rocker / TV */}
      {ovalKey("back", 95, 288, 38, 19, "‹", 17)}
      {ovalKey("home", 95, 350, 38, 19, "⌂", 15)}
      {ovalKey("menu", 95, 412, 38, 19, "☰", 14)}
      {volumeRocker()}
      {ovalKey("tv", 205, 412, 38, 19, "TV", 12)}

      {/* the maker marks */}
      <g opacity={0.4}>
        <rect
          x={142}
          y={482}
          width={16}
          height={16}
          rx={3}
          fill="none"
          stroke="var(--remote-label)"
          strokeWidth={1.2}
        />
        <path
          d="M147 485 q4 3 0 7 M153 485 q-4 3 0 7"
          stroke="var(--remote-label)"
          strokeWidth={1.2}
          fill="none"
        />
      </g>
      <text
        x={150}
        y={566}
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
