import { describe, expect, it } from "vitest";
import { alertLevel, compareTracks, threatScore } from "./alertRules";
import type { Track } from "./types";
const armed: Track = {
  msg_type: "track",
  track_id: "TRK-0002",
  t_utc: "2026-11-29T03:17:35.000Z",
  payload_status: "armed_or_loaded",
  p_real: 0.78,
  confirmations: ["AC-03", "AC-05"],
  threatened_sites: [{ site_id: "S-084", tier: 1, eta_s: 420, p_reach_10min: 0.5 }],
};
describe("alert thresholds", () => {
  it("alerts for armed, two confirmations, tier 1, ETA 420 and reach 0.5", () =>
    expect(alertLevel(armed)).toBe("Alert"));
  it("alerts for a tier 2 site", () =>
    expect(
      alertLevel({ ...armed, threatened_sites: [{ tier: 2, eta_s: 420, p_reach_10min: 0.5 }] }),
    ).toBe("Alert"));
  it("requires strictly less than 600 seconds", () =>
    expect(
      alertLevel({ ...armed, threatened_sites: [{ tier: 1, eta_s: 600, p_reach_10min: 0.5 }] }),
    ).toBe("Warning"));
  it("requires reach at least 0.5", () =>
    expect(
      alertLevel({ ...armed, threatened_sites: [{ tier: 1, eta_s: 420, p_reach_10min: 0.49 }] }),
    ).toBe("Warning"));
  it("does not alert on tier 3", () =>
    expect(
      alertLevel({ ...armed, threatened_sites: [{ tier: 3, eta_s: 420, p_reach_10min: 0.8 }] }),
    ).toBe("Warning"));
  it("watches with fewer than 2 confirmations", () =>
    expect(alertLevel({ ...armed, confirmations: ["AC-03"] })).toBe("Watch"));
  it("warns for a confirmed decoy", () =>
    expect(alertLevel({ ...armed, payload_status: "unloaded_or_decoy" })).toBe("Warning"));
  it("warns for confirmed unknown payload", () =>
    expect(alertLevel({ ...armed, payload_status: "unknown" })).toBe("Warning"));
  it("watches missing confirmation data", () =>
    expect(alertLevel({ msg_type: "track", track_id: "x", t_utc: armed.t_utc })).toBe("Watch"));
  it("weights decoys by 0.35", () =>
    expect(threatScore({ ...armed, payload_status: "unloaded_or_decoy" })).toBeCloseTo(
      0.78 * 0.35 * 0.5,
    ));
  it("weights unknown by 1.0", () =>
    expect(threatScore({ ...armed, payload_status: "unknown" })).toBeCloseTo(0.78 * 0.5));
  it("uses the maximum reach probability", () =>
    expect(
      threatScore({
        ...armed,
        threatened_sites: [{ p_reach_10min: 0.41 }, { p_reach_10min: 0.78 }],
      }),
    ).toBeCloseTo(0.78 * 0.78));
  it("sorts level before score", () =>
    expect(
      compareTracks(armed, { ...armed, payload_status: "unloaded_or_decoy", p_real: 1 }),
    ).toBeLessThan(0));
});

describe("alert hold and primary site", () => {
  it("holds an Alert for ALERT_HOLD_SECONDS after the last qualifying message", async () => {
    const { heldLevel, ALERT_HOLD_SECONDS } = await import("./alertRules");
    expect(heldLevel("Warning", undefined)).toBe("Warning");
    expect(heldLevel("Warning", ALERT_HOLD_SECONDS * 1000)).toBe("Alert");
    expect(heldLevel("Warning", ALERT_HOLD_SECONDS * 1000 + 1)).toBe("Warning");
    expect(heldLevel("Watch", 0)).toBe("Watch");
  });
  it("keeps the shown site until another leads by the margin", async () => {
    const { primarySite } = await import("./alertRules");
    const track = (a: number, b: number): Track => ({
      msg_type: "track",
      track_id: "T",
      t_utc: "2026-11-29T03:10:00Z",
      threatened_sites: [
        { site_id: "A", p_reach_10min: a, eta_s: 100, tier: 1 },
        { site_id: "B", p_reach_10min: b, eta_s: 90, tier: 1 },
      ],
    });
    expect(primarySite(track(0.9, 0.95), undefined)?.site_id).toBe("B");
    expect(primarySite(track(0.9, 0.95), "A")?.site_id).toBe("A");
    expect(primarySite(track(0.7, 0.95), "A")?.site_id).toBe("B");
    expect(primarySite(track(0.9, 0.9), undefined)?.site_id).toBe("B");
    expect(primarySite(track(0.9, 0.95), "gone")?.site_id).toBe("B");
  });
});
