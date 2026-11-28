import { describe, it, expect } from "vitest";
import { parseMessage, parseReplay, parseSites } from "./data";
describe("defensive data", () => {
  it("omits malformed optional telemetry", () =>
    expect(
      parseMessage({
        msg_type: "track",
        track_id: "T1",
        t_utc: "2026-11-29T03:10:00Z",
        p_real: "bad",
        state: { lat: 45, lon: 28, speed_mps: "bad" },
      }),
    ).toEqual({
      msg_type: "track",
      track_id: "T1",
      t_utc: "2026-11-29T03:10:00Z",
      state: { lat: 45, lon: 28 },
    }));
  it("rejects an invalid message timestamp", () =>
    expect(() => parseMessage({ msg_type: "track", track_id: "T1", t_utc: "bad" })).toThrow());
  it("rejects reversed replay dates", () =>
    expect(() =>
      parseReplay({
        meta: { t_start: "2026-11-29T03:10:00Z", t_end: "2026-11-29T03:09:00Z" },
        messages: [],
      }),
    ).toThrow());
  it("accepts missing site properties without inventing values", () =>
    expect(
      parseSites({
        type: "FeatureCollection",
        features: [
          {
            type: "Feature",
            geometry: {
              type: "Polygon",
              coordinates: [
                [
                  [28, 45],
                  [29, 45],
                  [29, 46],
                  [28, 45],
                ],
              ],
            },
            properties: null,
          },
        ],
      }).features[0]?.properties,
    ).toEqual({}));
});
