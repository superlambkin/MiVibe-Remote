import { useCallback, useState } from "react";
import { useI18n } from "../i18n";

export type Notify = (message: string, tone: "ok" | "error") => void;

/**
 * Run a call to the server and tell the user how it went.
 *
 * The screen is busy while the call runs, and an error is shown to the
 * user instead of being swallowed.  The message of success belongs to
 * the caller, because it often depends on the answer of the server.
 */
export function useApiCall(notify: Notify) {
  const { t } = useI18n();
  const [busy, setBusy] = useState(false);

  const run = useCallback(
    async (action: () => Promise<void>): Promise<boolean> => {
      setBusy(true);
      try {
        await action();
        return true;
      } catch (error) {
        notify(`${t("common.error")}: ${(error as Error).message}`, "error");
        return false;
      } finally {
        setBusy(false);
      }
    },
    [notify, t]
  );

  return { busy, run };
}
