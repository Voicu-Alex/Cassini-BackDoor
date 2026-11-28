import { describe, it, expect } from "vitest";
import { buildState, trimLead } from "./state";
import type { Message } from "./types";
const start = Date.parse("2026-11-29T03:10:00Z");
const messages: Message[] = [
  {
    msg_type: "track",
    track_id: "T1",
    t_utc: new Date(start).toISOString(),
    state: { lat: 45, lon: 28 },
  },
  {
    msg_type: "detection",
    node_id: "AC-03",
    t_utc: new Date(start).toISOString(),
    node_pos: { lat: 45, lon: 28 },
    gnss_status: { health: "suspected_jamming" },
  },
  {
    msg_type: "track",
    track_id: "T1",
    t_utc: new Date(start + 2000).toISOString(),
    state: { lat: 45.1, lon: 28.1 },
  },
];
describe("deterministic replay", () => {
  it("retains latest track and past positions only through t", () => {
    const picture = buildState(messages, start);
    expect(picture.tracks[0]?.trail).toEqual([{ lat: 45, lon: 28 }]);
    expect(picture.tracks[0]?.message.state?.lat).toBe(45);
  });
  it("gives the same state after backwards and forwards seeks", () => {
    const expected = buildState(messages, start + 2000);
    buildState(messages, start + 15000);
    buildState(messages, start);
    expect(buildState(messages, start + 2000)).toEqual(expected);
  });
  it("keeps a track nobody hears until its forecast arrival plus a minute, then stales it", () => {
    const at = (s: number) => new Date(start + s * 1000).toISOString();
    const site = (eta_s: number) => [{ site_id: "port", p_reach_10min: 0.9, tier: 1, eta_s }];
    // heard until second 10 with the port 100 s away, then only forecasts every 2 s
    const coasting = [
      {
        msg_type: "track" as const,
        track_id: "C",
        t_utc: at(10),
        last_heard_utc: at(10),
        threatened_sites: site(100),
      },
      ...Array.from({ length: 100 }, (_, i) => ({
        msg_type: "track" as const,
        track_id: "C",
        t_utc: at(12 + 2 * i),
        last_heard_utc: at(10),
        threatened_sites: site(Math.max(0, 98 - 2 * i)),
      })),
    ];
    const during = buildState(coasting, start + 90_000).tracks[0];
    expect(during?.stale).toBe(false);
    expect(during?.unheard_s).toBe(80);
    expect(buildState(coasting, start + 169_000).tracks[0]?.stale).toBe(false);
    expect(buildState(coasting, start + 171_000).tracks[0]?.stale).toBe(true);
  });
  it("stops an armed drone that goes silent inside a zone where it was last heard", () => {
    const inside = (dt: number, heardDt: number, lat: number): Message => ({
      msg_type: "track",
      track_id: "T9",
      t_utc: new Date(start + dt).toISOString(),
      last_heard_utc: new Date(start + heardDt).toISOString(),
      state: { lat, lon: 28 },
      payload_status: "armed_or_loaded",
      p_real: 0.99,
      confirmations: ["AC-1", "AC-2"],
      prediction: [{ dt_s: 60, lat: lat - 0.1, lon: 28 }],
      threatened_sites: [{ site_id: "S-1", p_reach_10min: 1, eta_s: 0, tier: 1 }],
    });
    // heard for 4 s while it closes on the site at 44.95, then silent; the forecast flies on
    const run = [0, 2000, 4000, 6000, 8000, 10000, 12000, 14000, 16000].map((dt, i) =>
      inside(dt, Math.min(dt, 4000), 45 - i * 0.01),
    );
    const centres = { "S-1": [44.95, 28] as [number, number] };
    const at = (dt: number, list = run) => buildState(list, start + dt, [], {}, centres).tracks[0];
    expect(at(4000)?.level).toBe("Alert");
    expect(at(4000)?.impact).toBe(false);
    // silent for 6 s, but the forecast has only just reached the site: still on its way
    expect(at(10000)?.impact).toBe(false);
    expect(at(10000)?.message.state?.lat).toBeCloseTo(44.95);
    // the forecast has flown past the site: the track stops at the site
    const silent = at(14000);
    expect(silent?.impact).toBe(true);
    expect(silent?.level).toBe("Alert");
    expect(silent?.stale).toBe(false);
    expect(silent?.message.state?.lat).toBeCloseTo(44.95);
    expect(silent?.message.prediction).toBeUndefined();
    expect(silent?.trail).toHaveLength(6);
    // without the site's position nothing is claimed
    expect(buildState(run, start + 14000).tracks[0]?.impact).toBe(false);
    // heard again: the track moves on
    const again = at(18000, [...run, inside(18000, 18000, 44.9)]);
    expect(again?.impact).toBe(false);
    expect(again?.message.state?.lat).toBe(44.9);
  });
  it("stales after 10 seconds, not at 10 seconds", () => {
    expect(buildState(messages, start + 12000).tracks[0]?.stale).toBe(false);
    expect(buildState(messages, start + 12001).tracks[0]?.stale).toBe(true);
  });
  it("hears for 3 seconds", () => {
    expect(buildState(messages, start + 3000).nodes[0]?.hearing).toBe(true);
    expect(buildState(messages, start + 3001).nodes[0]?.hearing).toBe(false);
  });
  it("starts baseline nodes ok until a detection arrives", () =>
    expect(
      buildState(messages, start - 1, [{ node_id: "AC-03", lat: 45, lon: 28 }]).nodes[0]?.health,
    ).toBe("ok"));
  it("uses the latest GNSS health", () =>
    expect(buildState(messages, start).nodes[0]?.health).toBe("suspected_jamming"));
  it("keeps missing GNSS health missing instead of fabricating ok", () =>
    expect(
      buildState(
        [{ msg_type: "detection", node_id: "AC-03", t_utc: new Date(start).toISOString() }],
        start,
      ).nodes[0]?.health,
    ).toBeUndefined());
});

describe("trimLead", () => {
  const meta = {
    note: "",
    t_start: "2026-11-29T03:10:00.000Z",
    t_end: "2026-11-29T03:20:00.000Z",
    demo_site: "S",
  };
  const at = (t: string) => ({ msg_type: "track" as const, track_id: "T", t_utc: t });
  const heard = (t: string) => ({ msg_type: "detection" as const, node_id: "N", t_utc: t });
  it("starts thirty seconds before the first track, past an earlier false alarm", () => {
    const r = trimLead({
      meta,
      nodes: [],
      truth: [],
      messages: [heard("2026-11-29T03:12:00.000Z"), at("2026-11-29T03:18:05.000Z")],
    });
    expect(r.meta.t_start).toBe("2026-11-29T03:17:35.000Z");
    expect(r.meta.t_end).toBe(meta.t_end);
  });
  it("starts ten seconds before the first message when nothing was tracked", () => {
    const r = trimLead({
      meta,
      nodes: [],
      truth: [],
      messages: [heard("2026-11-29T03:18:05.000Z")],
    });
    expect(r.meta.t_start).toBe("2026-11-29T03:17:55.000Z");
  });
  it("leaves a recording that starts with a message, or has none, as it is", () => {
    const early = { meta, nodes: [], truth: [], messages: [at("2026-11-29T03:10:04.000Z")] };
    expect(trimLead(early)).toBe(early);
    const empty = { meta, nodes: [], truth: [], messages: [] };
    expect(trimLead(empty)).toBe(empty);
  });
});
