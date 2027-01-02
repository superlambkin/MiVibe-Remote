/**
 * The words of the strip of the state for the glasses.
 *
 * The battery and the connection are two different things.  The battery
 * is often an old number, from the time the glasses answered.  So the
 * strip must not say "connected" when they do not answer, or the screen
 * tells two things that do not agree with each other.
 */

export function glassesBatteryText(
  battery: number | null | undefined,
  bluetoothConnected: boolean | null | undefined,
  connected: string,
  notConnected: string,
  charging?: boolean | null,
  chargingLabel = ""
): string {
  const isCharging = charging === true && Boolean(chargingLabel);
  if (typeof battery === "number") {
    if (isCharging) {
      return bluetoothConnected
        ? `${chargingLabel} · ${battery}%`
        : `${battery}% · ${chargingLabel}`;
    }
    return bluetoothConnected
      ? `${connected} · ${battery}%`
      : `${battery}% · ${notConnected}`;
  }
  if (isCharging) {
    return chargingLabel;
  }
  return bluetoothConnected ? connected : notConnected;
}
