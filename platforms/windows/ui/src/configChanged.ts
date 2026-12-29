/**
 * Tell whether two settings are the same.
 *
 * The order of the names is not looked at, because it changes when the
 * settings are read again, and a change of the order is not a change of
 * the settings.
 */
export function sameConfig(left: unknown, right: unknown): boolean {
  if (left === right) return true;
  if (left === null || right === null) return false;
  if (Array.isArray(left) || Array.isArray(right)) {
    if (!Array.isArray(left) || !Array.isArray(right)) return false;
    if (left.length !== right.length) return false;
    return left.every((item, index) => sameConfig(item, right[index]));
  }
  if (typeof left === "object" && typeof right === "object") {
    const leftKeys = Object.keys(left as Record<string, unknown>).sort();
    const rightKeys = Object.keys(right as Record<string, unknown>).sort();
    if (leftKeys.length !== rightKeys.length) return false;
    if (leftKeys.some((key, index) => key !== rightKeys[index])) return false;
    return leftKeys.every((key) =>
      sameConfig(
        (left as Record<string, unknown>)[key],
        (right as Record<string, unknown>)[key]
      )
    );
  }
  return left === right;
}
