import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { isValidCell } from "h3-js";
import { parseCsv, parseHotspots, parseVessels, parseWatchlist } from "./space";
const file = (name: string) => readFileSync(`public/data/${name}`, "utf8");
describe("space layer files", () => {
  it("parses quoted cells and reports a missing column", () => {
    expect(parseCsv('a,b\n"x, y","say ""hi"""\n', ["a"])).toEqual([{ a: "x, y", b: 'say "hi"' }]);
    expect(() => parseCsv("a,b\n1,2\n", ["rank"])).toThrow("missing column rank");
  });
  it("reads the committed watchlist: 20 valid cells per target", () => {
    const cells = parseWatchlist(file("next_week_watchlist.csv"));
    expect(cells).toHaveLength(80);
    expect(cells.every((c) => isValidCell(c.h3))).toBe(true);
    expect(cells.filter((c) => c.target === "drone")).toHaveLength(20);
  });
  it("reads the committed hotspots", () => {
    const cells = parseHotspots(file("h3_hotspots.csv"));
    expect(cells).toHaveLength(20);
    expect(cells.every((c) => isValidCell(c.h3))).toBe(true);
  });
  it("counts vessel objects, not detections", () => {
    const text =
      "target,acq_utc,lat,lon,object_id,ais_checked,ais_matched,persistent\n" +
      "A,2026-11-20T00:00:00Z,45,29,0,True,False,False\n" +
      "A,2026-11-24T00:00:00Z,45.1,29.1,0,True,False,False\n" +
      "A,2026-11-24T00:00:00Z,46,30,1,True,True,False\n" +
      "B,2026-11-24T00:00:00Z,44,28,0,False,False,False\n";
    const objects = parseVessels(text);
    expect(objects.map((o) => [o.area, o.passes, o.dark, o.lat])).toEqual([
      ["A", 2, true, 45.1],
      ["A", 1, false, 46],
      ["B", 1, false, 44],
    ]);
    expect(parseVessels(file("sar_vessel_scan.csv")).length).toBeGreaterThan(0);
  });
});
