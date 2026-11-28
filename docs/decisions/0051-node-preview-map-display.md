# 0051: How the node preview map stays readable

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: superseded in part by [0054](0054-one-module-a-map.md) (the separate preview file)
- Supersedes: —
- Affects: `module_a/out/nodes_preview.html`; later the nodes layer of `module_a/out/map.html`; Module A

## Context
With one circle per site, Constanța showed about 15 overlapping red Tier 1 rings with orange Tier 2 rings tangled inside them, and 79 numbered dots would cover the city. Omar asked to keep only the red where it encloses the orange, to add a red fill that can be switched on and off, and to keep the dots.

## Decision
- **Rings:**
  - Tier 1 rings are merged into one red outline per connected area.
  - A Tier 2 ring is hidden when at least 90 % of its area lies inside the red area (`HIDE_INSIDE`). The remaining Tier 2 rings are merged into orange outlines.
  - Hovering an outline lists its sites.
  - This is display only: hidden Tier 2 sites still count in the placement.
- **Red fill:** a separate layer fills the Tier 1 area at 15 % opacity. It's off when the map opens.
- **Sensor reach:** the 2 km discs of all nodes are merged into one light-blue area. It's all one colour so it isn't confused with the tier colours.
- **Dots:**
  - AC-01 to AC-18 are numbered (`N_NUMBERED`).
  - The other detect nodes are small solid blue dots. Locate nodes are white dots with a blue ring.
  - Hovering a dot gives its id, role, height and the sites it hears.
- **On at start:** sensor reach, zones, sensors. **Off:** red fill, ring points, satellite.
- No marker clustering: clusters would hide the spatial pattern.
- The map opens fitted to the Tier 1/2 zones, with a legend.

## Alternatives considered
- Colouring the sensor discs by the tier they protect, red or yellow, with a 90 % absorption rule: dropped, because red would then mean both "important zone" and "what a sensor hears".
- Numbers on every dot: unreadable at 79 nodes.

## Consequences
- Per-site rings are no longer drawn, so a site's own ring share is in the outline's hover text and in `nodes_report.md`, not on the map.
