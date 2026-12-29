import type { MessageKey } from "../i18n/messages";
import { ApiError } from "../api/client";

/**
 * The words of an error, in the language of the user.
 *
 * The server sends the key of the words with the error, so the screen
 * can say them in Japanese, Chinese or English.  An error without a key
 * is said as it came.
 */
export function errorWords(
  t: (key: MessageKey) => string,
  error: unknown
): string {
  const message = error instanceof Error ? error.message : String(error);
  const key = error instanceof ApiError ? error.key : "";
  if (!key) {
    return `${t("common.error")}: ${message}`;
  }
  let words = t(key as MessageKey);
  if (words === key) {
    // The key is not known, so the message of the server is said.
    return `${t("common.error")}: ${message}`;
  }
  const params = error instanceof ApiError ? error.params : {};
  for (const [name, value] of Object.entries(params)) {
    words = words.replace(`{${name}}`, value);
  }
  return `${t("common.error")}: ${words}`;
}
