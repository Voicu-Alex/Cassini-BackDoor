// The map is drawn on a canvas, which cannot read CSS variables: colours are resolved once.
const cache: Record<string, string> = {};
export function col(name: string): string {
  if (typeof document === "undefined") return "#888";
  return (cache[name] ??=
    getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#888");
}
