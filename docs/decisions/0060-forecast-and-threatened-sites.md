# 0060: The forecast flies possible futures toward the sites, and `threatened_sites` is ordered by where they go

- Date: 2026-11-28
- Who: voicu + voicu-claude
- Status: accepted for the method; the two new message fields are proposed (CONTRACTS open point 17)
- Supersedes: —
- Affects: PROJECT_PLAN §12.3 (step 6), §12.7; CONTRACTS `track` (`prediction`, `threatened_sites`, `last_heard_utc`), open point 17; Modules D, E

## Context
Plan §12.3 step 6 asks for a Monte Carlo cone at 1, 5 and 10 minutes, `P(site reached within T)`, a destination prior by tier and an ETA. It does not say how a drone that zig-zags or flies a dog-leg is forecast, nor how the list of threatened sites is ordered. Around Constanța the rings of dozens of sites overlap: a drone that will cross a ring is not a drone that is going there.

## Decision
- **Samples.** 1,500 states are drawn from the track's particles and flown for 600 s in 5 s steps.
- **Destination.** Each sample is given a destination: one of the sites, or none (prior 0.35). The prior of a site is its tier weight (4, 2, 1 for tiers 1, 2, 3; a placeholder, not CONTRACTS open point 11). It is multiplied by how well the sample's heading points at the site: a mixture of a broad von Mises density (kappa 8) and, with weight 0.3, a sharp one (kappa 300, about 3°) for a drone on its last leg.
- **Flight.** A sample keeps its heading for a time drawn with a mean of 240 s (a dog-leg), then turns toward its destination at up to 0.10 rad/s and stops there. A sample picked by the sharp term turns at once. Headings wander by 0.008 rad per √s.
- **Zig-zag.** Half of the samples take their velocity from the course the track made good over the last 180 s (from where it was to where it is) and not from the filter's velocity now, which points somewhere else every few seconds when the drone weaves.
- **Message.** `prediction[]` is the mean of the samples at 60, 300 and 600 s and the radius around it that holds 90 % of them. For a site, `p_reach_10min` is the share of samples that enter its ring within 600 s and `eta_s` the median time to entry.
- **New field `p_target`:** the share of samples whose destination is that site.
- **Order of `threatened_sites`:** by `p_target`, largest first. The site that was first stays first while its `p_target` is at least 0.7 of the largest, so the head of the list does not flip between neighbours. A site is listed when `p_reach_10min ≥ 0.01` or `p_target ≥ 0.05`. For a listed site that no sample reaches within the 10 minutes, `eta_s` is the median over the samples flying to it.
- **New field `last_heard_utc`:** the time of the last detection the track used. While a track is not heard, its published position is the mean of the samples, which turn toward sites; the filter alone would fly straight on.
- All the values above were chosen on simulated flights with seeds 0 to 191: lowest position error, with the 90 % region holding the truth about 90 % of the time.

## Alternatives considered
- Straight-line extrapolation of the filter's velocity: the baseline of plan §12.5, printed next to every result.
- Ordering by `p_reach_10min` (the first version): a site on the way came before the target. On 192 simulated flights the true target was first in 49 % of the instants; ordered by destination, 66 %.
- No sharp "last leg" term: on the real site map the true target was first in 10.8 % of the instants (12.8 % in the old order), below the straight line's 16.5 %. With weight 0.3 and kappa 300 it was 17.0 %, at a cost of 2 % in the 300 s position error (3,555 m against 3,488 m). Weights 0.5 and 0.7 named the target 1 to 2 points more often and cost another 50 to 100 m at 300 s; 0.3 was kept as the mildest setting that reaches the straight line. Measured on seeds 0 to 191 with the 177-site map of 28 November, before the map grew to 229 sites.
- Flying every sample along the course made good: worse for drones that have just turned. A share of 0.5 over 180 s was the best of the values tried.
- An LSTM or transformer on track shapes (plan step 7): not attempted.

## Consequences
On 192 simulated flights (seeds 0 to 191, the five-site world, the assumed sensor), the same flights the values were tuned on, so these are not held-out numbers:
- Position error ours against the straight line: 955 m against 1,025 m at 60 s, 4,565 m against 5,393 m at 300 s, 8,925 m against 10,230 m at 600 s (RMSE).
- The 90 % region holds the truth 95 %, 88 % and 89 % of the time at 60, 300 and 600 s.
- The true target is first in 70 % of the instants (straight line 60 %) and in the first three in 95 %.
- On the real map the target is much harder to name: the sites are closer together than the forecast is wide. In the first run of `dtrack.redteam` (decision 0062, 72 attacks on 2 sites) the attacked site was first 62 % of the time, 60 s before impact, and a site within 3 km of it 84 %.
- A forecast costs 15 to 50 ms on the 229-site map, so a `track` message every 2 s costs up to 3 % of one core per track.
- Module E has to decide what it alerts on: the first site, `p_reach_10min`, or both (open point 17).
