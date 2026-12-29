import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { IconSection } from "../sections/IconSection";
import { I18nProvider } from "../i18n";
import { api } from "../api/client";

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>(
    "../api/client"
  );
  return {
    ...actual,
    api: {
      ...actual.api,
      iconCandidates: vi.fn(async () => ({
        candidates: ["pink", "orange", "silver", "brown", "yellow"],
        current: "pink",
      })),
      iconCandidateUrl: (name: string) => `/api/icon/candidate/${name}`,
      chooseIcon: vi.fn(async (candidate: string) => ({
        candidates: ["pink", "orange", "silver", "brown", "yellow"],
        current: candidate,
      })),
    },
  };
});

function renderIcons() {
  return render(
    <I18nProvider>
      <IconSection notify={() => {}} />
    </I18nProvider>,
  );
}

describe("the picture of the program", () => {
  it("offers every candidate", async () => {
    renderIcons();

    await screen.findByText("ピンク");
    for (const name of ["ピンク", "オレンジ", "シルバー", "ブラウン", "イエロー"]) {
      expect(screen.getByText(name)).toBeTruthy();
    }
  });

  it("shows the candidate that is in use", async () => {
    renderIcons();

    await screen.findByText("使用中");
    expect(screen.getAllByText("使用中")).toHaveLength(1);
  });

  it("can be changed by the user", async () => {
    renderIcons();

    const button = await screen.findByText("オレンジ");
    fireEvent.click(button);

    await waitFor(() => {
      expect(api.chooseIcon).toHaveBeenCalledWith("orange");
    });
  });
});
