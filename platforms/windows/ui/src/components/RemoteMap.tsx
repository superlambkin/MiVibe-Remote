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
 * The remote drawn after the aluminium device: a tall body, two round keys
 * on top, the large circular dial, then a column of round keys beside a
 * vertical volume rocker.
 */
export function RemoteMap({ selected, bindings, onSelect }: RemoteProps) {
  const isAssigned = (id: string) => (bindings[id]?.length ?? 0) > 0;

  const roundKey = (
    id: string,
    cx: number,
    cy: number,
    radius: number,
    glyph: string
  ) => {
    const active = selected === id;
    const assigned = isAssigned(id);
    return (
      <g
        key={id}
        className={`remote__key${active ? " remote__key--selected" : ""}`}
        onClick={() => onSelect(id)}
      >
        <circle
          cx={cx}
          cy={cy}
          r={radius}
          fill={active ? "var(--amber)" : "var(--remote-key)"}
          stroke={active ? "var(--amber)" : "var(--remote-key-edge)"}
          strokeWidth={active ? 1.6 : 1}
        />
        <text
          x={cx}
          y={cy + (glyph.length > 1 ? 3.5 : 4.5)}
          textAnchor="middle"
          fontSize={glyph.length > 1 ? 10 : 13}
          fontFamily="var(--font-body)"
          fill={active ? "#1a1206" : "var(--remote-label)"}
        >
          {glyph}
        </text>
        {assigned && !active ? (
          <circle
            cx={cx + radius * 0.68}
            cy={cy - radius * 0.68}
            r={3}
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
    rotation: number,
    glyph: string
  ) => {
    const active = selected === id;
    return (
      <g
        key={id}
        className={`remote__key${active ? " remote__key--selected" : ""}`}
        onClick={() => onSelect(id)}
        transform={`rotate(${rotation} 110 158)`}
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
          fill={active ? "var(--amber)" : "rgba(190,205,225,0.55)"}
        >
          {glyph}
        </text>
      </g>
    );
  };

  const volumeRocker = () => {
    const activeUp = selected === "volume_up";
    const activeDown = selected === "volume_down";
    return (
      <g
        className="remote__key"
        onClick={() => onSelect("volume_up")}
      >
        <rect
          x={132}
          y={252}
          width={44}
          height={86}
          rx={22}
          fill="var(--remote-dial)"
          stroke={activeUp || activeDown ? "var(--amber)" : "var(--remote-dial-edge)"}
          strokeWidth={activeUp || activeDown ? 1.6 : 1}
        />
        <line
          x1={143}
          y1={295}
          x2={165}
          y2={295}
          stroke="rgba(190,205,225,0.28)"
          strokeWidth={1}
        />
        <text
          x={154}
          y={283}
          textAnchor="middle"
          fontSize={15}
          fill={activeUp ? "var(--amber)" : "rgba(190,205,225,0.6)"}
          onClick={(event) => {
            event.stopPropagation();
            onSelect("volume_up");
          }}
        >
          +
        </text>
        <text
          x={154}
          y={322}
          textAnchor="middle"
          fontSize={15}
          fill={activeDown ? "var(--amber)" : "rgba(190,205,225,0.6)"}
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
      viewBox="0 0 220 470"
      role="img"
      aria-label="remote"
    >
      <defs>
        <linearGradient id="remoteBody" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0%" stopColor="var(--remote-body-a)" />
          <stop offset="45%" stopColor="var(--remote-body-b)" />
          <stop offset="100%" stopColor="var(--remote-body-a)" />
        </linearGradient>
        <linearGradient id="remoteDial" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#2b3442" />
          <stop offset="100%" stopColor="#0b1017" />
        </linearGradient>
        <filter id="remoteShadow" x="-40%" y="-20%" width="180%" height="150%">
          <feDropShadow
            dx="0"
            dy="14"
            stdDeviation="16"
            floodColor="#000"
            floodOpacity="0.45"
          />
        </filter>
      </defs>

      <g filter="url(#remoteShadow)">
        <rect
          x={38}
          y={8}
          width={144}
          height={454}
          rx={62}
          fill="url(#remoteBody)"
          stroke="var(--remote-body-edge)"
          strokeWidth={1.2}
        />
      </g>

      {/* the two round keys on top */}
      {roundKey("power", 82, 40, 17, "⏻")}
      {roundKey("mic", 138, 40, 17, "◉")}

      {/* the circular dial */}
      <circle
        cx={110}
        cy={158}
        r={62}
        fill="url(#remoteDial)"
        stroke="var(--remote-dial-edge)"
        strokeWidth={1}
      />
      {dialArrow("up", 110, 106, 0, "▲")}
      {dialArrow("right", 158, 158, 90, "▶")}
      {dialArrow("down", 110, 210, 180, "▼")}
      {dialArrow("left", 62, 158, 270, "◀")}
      <g
        className={`remote__key${
          selected === "ok" ? " remote__key--selected" : ""
        }`}
        onClick={() => onSelect("ok")}
      >
        <circle
          cx={110}
          cy={158}
          r={27}
          fill={selected === "ok" ? "var(--amber)" : "#1b2330"}
          stroke={
            selected === "ok" ? "var(--amber)" : "var(--remote-dial-edge)"
          }
          strokeWidth={selected === "ok" ? 1.6 : 1}
        />
        <text
          x={110}
          y={162}
          textAnchor="middle"
          fontSize={11}
          fontFamily="var(--font-display)"
          fill={selected === "ok" ? "#1a1206" : "rgba(190,205,225,0.72)"}
        >
          OK
        </text>
      </g>

      {/* the column of round keys and the vertical volume rocker */}
      {roundKey("back", 82, 268, 17, "‹")}
      {roundKey("home", 82, 306, 17, "⌂")}
      {roundKey("menu", 82, 344, 17, "☰")}
      {volumeRocker()}
      {roundKey("tv", 82, 382, 17, "TV")}

      {/* the maker marks */}
      <g opacity={0.45}>
        <rect
          x={104}
          y={406}
          width={12}
          height={12}
          rx={2}
          fill="none"
          stroke="var(--remote-label)"
          strokeWidth={1}
        />
        <path
          d="M108 408 q3 2 0 5 M112 408 q-3 2 0 5"
          stroke="var(--remote-label)"
          strokeWidth={1}
          fill="none"
        />
      </g>
      <text
        x={110}
        y={440}
        textAnchor="middle"
        fontSize={11}
        letterSpacing={2}
        fontFamily="var(--font-display)"
        fill="var(--remote-label)"
        opacity={0.8}
      >
        xiaomi
      </text>
    </svg>
  );
}
