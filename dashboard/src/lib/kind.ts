import type { Track } from "./types";

// What the tracker says a contact is, in the operator's words. The tracker reports an
// airframe class and whether it carries a load; it does not name a model. An armed
// fixed-wing drone is the Shahed pattern and an unloaded one the Gerbera decoy pattern, so
// they are called "Shahed-type" and "Gerbera-type", never by the bare model name.
export interface Kind {
  label: string;
  short: string;
}
export function trackKind(m: Pick<Track, "class" | "payload_status">): Kind {
  switch (m.class) {
    case "drone_fixed_wing":
      if (m.payload_status === "armed_or_loaded")
        return { label: "Shahed-type attack drone", short: "Shahed type" };
      if (m.payload_status === "unloaded_or_decoy")
        return { label: "Gerbera-type decoy drone", short: "Gerbera type" };
      return { label: "Fixed-wing drone", short: "Drone" };
    case "drone_multirotor":
      return { label: "Multirotor drone", short: "Multirotor" };
    case "aircraft_helicopter":
      return { label: "Other aircraft, not a drone", short: "Not a drone" };
    case "vehicle_road":
      return { label: "Road vehicle", short: "Vehicle" };
    case "background_wind":
      return { label: "Wind noise", short: "Wind" };
    default:
      return { label: "Unidentified", short: "Unknown" };
  }
}
