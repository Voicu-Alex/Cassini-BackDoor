import { describe, expect, it } from "vitest";
import { nextJump, type Tick } from "./jump";

const ticks: Tick[] = [
  { t: 30_000, kind: "track", id: "B" },
  { t: 10_000, kind: "track", id: "A" },
  { t: 12_000, kind: "alert", id: "A" },
];
describe("nextJump", () => {
  it("goes to the first track while the recording is before it", () => {
    expect(nextJump(ticks, 0)).toEqual({ label: "Jump to first track", t: 10_000 });
  });
  it("goes to the next track once the first has been reached, skipping alerts", () => {
    expect(nextJump(ticks, 10_000)).toEqual({ label: "Jump to next track", t: 30_000 });
    expect(nextJump(ticks, 20_000)).toEqual({ label: "Jump to next track", t: 30_000 });
  });
  it("goes back to the first track after the last one", () => {
    expect(nextJump(ticks, 30_000)).toEqual({ label: "Back to first track", t: 10_000 });
  });
  it("has nothing to offer without tracks", () => {
    expect(nextJump([{ t: 5, kind: "alert", id: "A" }], 0)).toBeUndefined();
  });
});
