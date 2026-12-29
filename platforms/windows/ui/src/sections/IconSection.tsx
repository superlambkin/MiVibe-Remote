import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import { useI18n } from "../i18n";
import { Card } from "../components/Primitives";
import { useApiCall } from "../components/useApiCall";
import { errorWords } from "../components/errorWords";

/**
 * The picture of the program.
 *
 * There are five pictures, and the user picks the one that is the
 * clearest.  The picture is shown in the tray, in the taskbar and on the
 * shortcut of the desktop, so the choice is seen right away.
 */

/** The word of every candidate, by the name of the candidate. */
const NAMES: Record<string, string> = {
  pink: "icon.name.pink",
  orange: "icon.name.orange",
  silver: "icon.name.silver",
  brown: "icon.name.brown",
  yellow: "icon.name.yellow",
};

export function IconSection({
  notify,
}: {
  notify: (message: string, tone: "ok" | "error") => void;
}) {
  const { t } = useI18n();
  const { busy, run } = useApiCall(notify);
  const [candidates, setCandidates] = useState<string[]>([]);
  const [current, setCurrent] = useState("");

  const load = useCallback(async () => {
    try {
      const answer = await api.iconCandidates();
      setCandidates(answer.candidates ?? []);
      setCurrent(answer.current ?? "");
    } catch (error) {
      notify(errorWords(t, error), "error");
    }
  }, [notify, t]);

  useEffect(() => {
    void load();
  }, [load]);

  const choose = (name: string) =>
    run(async () => {
      const answer = await api.chooseIcon(name);
      setCandidates(answer.candidates ?? candidates);
      setCurrent(answer.current ?? name);
      notify(t("icon.chosen"), "ok");
    });

  const nameOf = (candidate: string): string =>
    t((NAMES[candidate] ?? "icon.name.pink") as never);

  return (
    <>
      <Card title={t("icon.title")} hint={t("icon.hint")}>
        <div className="icons">
          {candidates.map((name) => (
            <button
              key={name}
              type="button"
              className={
                "icons__item" + (name === current ? " icons__item--active" : "")
              }
              onClick={() => void choose(name)}
              disabled={busy}
              title={nameOf(name)}
            >
              <img
                className="icons__picture"
                src={api.iconCandidateUrl(name)}
                alt={nameOf(name)}
              />
              <span className="icons__label">{nameOf(name)}</span>
              {name === current ? (
                <span className="icons__mark">{t("icon.current")}</span>
              ) : null}
            </button>
          ))}
        </div>
      </Card>
    </>
  );
}
