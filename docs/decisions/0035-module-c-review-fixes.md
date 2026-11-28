# 0035: Module C after review: lowest-fundamental f0, weighted real recordings, odd multirotor orders, safer service

- Date: 2026-11-28
- Who: flavius + flavius-claude
- Status: accepted
- Supersedes: 0034 in part (the `est_rpm` rule); extends 0032 and 0033
- Affects: CONTRACTS (frame byte 7-8 meaning, `detection.extra.est_rpm`, open points 5, 6, 9); PROJECT_PLAN §11.4, §11.6; Modules B, C and D

## Context
A review of the C2/C3 branch, checked against the data:
- The node reference reported the shaft rate on some frames and the blade rate (twice it) on others, even within one engine type (Shahed-class f0 from 93 to 211 Hz). H1..H4 then meant different engine orders from frame to frame, the 160 Hz rule for `est_rpm` could jump by two, and Ciobo's firmware could pick either.
- Multirotor training frames were 1,718 synthetic against 48 real; the synthetic multirotor had no odd shaft orders.
- An unknown node id raised an error and the frame was dropped; the velocity feedback took the track point nearest the node over a whole flight, which is the closest approach, where the radial speed is zero.
The review also blamed the HPS threshold for the lost real drone frames; the calibration data of 0032 shows the flatness threshold sets that (the HPS threshold changes it by 1.5 points), so the HPS threshold is unchanged.

## Decision
- Lowest-fundamental rule (node reference, proposed to Ciobo for the meaning of f0): after the HPS, if the comb also has energy at f/2 and 3f/2 (both 6 dB over the local floor, or one 10 dB over it), f0 = f/2; at most twice, never below 50 Hz. Fixed-wing frames now report the shaft rate in 96-98 % of frames.
- `est_rpm` = 60 x f0 at the source for every class.
- The synthetic multirotor has weak odd shaft orders (3 at -18 dB, 5 at -22 dB), as blade asymmetry gives.
- Head 1 weights real recordings against synthetic frames. The weight (1, 3, 10 or 30) is chosen by macro-F1 on a validation split of the training recordings (ESC-50 fold 4, Svanström clips 011-020); the test set is not used. Chosen: 3.
- Service: a node id missing from `nodes.json` uses its `_default` profile (position unknown: `hpe_m` 1000, null GNSS details, no direction finding) with a warning. Velocity feedback: with `t_utc` in the messages, the latest message per track at most 10 s before the detection; without it, the last message per track. A warning when scikit-learn differs from the version the models were saved with.

## Alternatives considered
- f0 = the strongest comb (blade rate): simpler, but the multirotor shaft order and the fixed-wing firing orders lose their meaning, and the plan's physics (§11.3: the 4th shaft order is the 4-cylinder firing) stops applying.
- Real weight 10 or 30: lower validation macro-F1 and drone recall than 3.
- Lower the HPS threshold: see Context.

## Consequences
- Real held-out drone recall 0.529 -> 0.588 (34 frames); false drone frames per hour of ESC-50 32.8 -> 28.4, and 2.5 -> 1.1 per hour when 3 frames of a clip must agree; payload accuracy (synthetic) 0.942 -> 0.956; synthetic drone recall 0.949 -> 0.937.
- `est_rpm` within 10 %: 82 % of Gerbera-class and 69 % of Shahed-class frames (the rest are mostly frames before the Doppler fit); multirotors read twice too high in about two frames out of three, because their shaft order is usually too weak to hear.
- Gates 3-4 still rarely act on the public clips: of 132 real test clips with a frame, 43 have the 4 frames gate 3a needs and 15 span the 5 s gate 3b needs.
