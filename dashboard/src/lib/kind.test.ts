import { describe, expect, it } from "vitest";
import { trackKind } from "./kind";

describe("trackKind", () => {
  it("names the kinds the recordings contain", () => {
    expect(trackKind({ class: "drone_fixed_wing", payload_status: "armed_or_loaded" }).label).toBe(
      "Shahed-type attack drone",
    );
    expect(
      trackKind({ class: "drone_fixed_wing", payload_status: "unloaded_or_decoy" }).short,
    ).toBe("Gerbera type");
    expect(
      trackKind({ class: "aircraft_helicopter", payload_status: "unloaded_or_decoy" }).short,
    ).toBe("Not a drone");
    expect(trackKind({}).label).toBe("Unidentified");
  });
});
