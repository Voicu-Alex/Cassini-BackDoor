import { describe, expect, it } from "vitest";
import { alertNotices } from "./notify";

describe("alert notices", () => {
  it("sends one notice per alert, then one more when it becomes a possible impact", () => {
    const sent = new Set<string>();
    const alert = { id: "TRK-1", site: "Portul Midia", eta_s: 77, impact: false };
    const first = alertNotices([alert], sent, true);
    expect(first).toHaveLength(1);
    expect(first[0]?.title).toBe("Alert · Portul Midia");
    expect(first[0]?.body).toContain("ETA 01:17");
    expect(first[0]?.body).toContain("simulated");
    expect(alertNotices([alert], sent, true)).toHaveLength(0);
    const hit = alertNotices([{ ...alert, impact: true }], sent, true);
    expect(hit.map((n) => n.title)).toEqual(["Possible impact · Portul Midia"]);
    // same tag: the phone replaces the alert with the impact instead of stacking them
    expect(hit[0]?.tag).toBe(first[0]?.tag);
  });
  it("does not label a live alert as simulated", () => {
    const [n] = alertNotices(
      [{ id: "T", site: "S", eta_s: undefined, impact: false }],
      new Set(),
      false,
    );
    expect(n?.body).not.toContain("simulated");
  });
});
