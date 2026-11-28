// What the timeline's jump button does at a given moment of a recording.
export interface Tick {
  t: number;
  kind: "track" | "alert";
  id: string;
}
export interface Jump {
  label: string;
  t: number;
}
// Before the first track the button goes to it. After that it goes to the next track
// that starts later, and once there is none it goes back to the first.
export function nextJump(ticks: Tick[], time: number): Jump | undefined {
  const starts = ticks
    .filter((x) => x.kind === "track")
    .map((x) => x.t)
    .sort((a, b) => a - b);
  const first = starts[0];
  if (first === undefined) return undefined;
  if (time < first) return { label: "Jump to first track", t: first };
  // half a second of slack: the clock may sit a few milliseconds off the tick it jumped to
  const next = starts.find((t) => t > time + 500);
  return next !== undefined
    ? { label: "Jump to next track", t: next }
    : { label: "Back to first track", t: first };
}
