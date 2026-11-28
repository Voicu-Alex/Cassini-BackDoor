# Module C2/C3 evaluation (written by `module_c/build.py`)

Trained 2026-11-28T14:53:46Z. Numbers below are measured, not typed in; rerun the script to reproduce them.

## Data

| Source | Windows (1 s) | Frames sent by the node (gates 1-2) |
|---|---|---|
| esc50/test | 2000 | 282 |
| esc50/train | 8000 | 1039 |
| svanstrom/test | 300 | 117 |
| svanstrom/train | 600 | 162 |
| synth/test | 7200 | 4515 |
| synth/train | 17280 | 11425 |

Real recordings: ESC-50 (folds 1-4 train, 5 test) and the Svanström outdoor clips (001-020 train, 021-030 test). Synthetic events: physics synthesiser, test events from other seeds. Fixed-wing drones and every payload label exist only in synthetic data.

## Head 1: what made the sound

Real recordings never seen in training: macro-F1 0.579 over the classes they contain (no real fixed-wing drone exists). Drone recall 0.588 on 34 real drone frames (Svanström multirotors); 22 of 365 non-drone frames called a drone.

| class | precision | recall | f1 | frames |
|---|---|---|---|---|
| drone_fixed_wing | 0.0 | 0.0 | 0.0 | 0 |
| drone_multirotor | 0.556 | 0.588 | 0.571 | 34 |
| aircraft_helicopter | 0.762 | 0.615 | 0.681 | 104 |
| vehicle_road | 0.448 | 0.206 | 0.283 | 63 |
| background_wind | 0.709 | 0.874 | 0.783 | 198 |

Synthetic test: macro-F1 0.946, drone recall 0.937 on 1380 frames.

| class | precision | recall | f1 | frames |
|---|---|---|---|---|
| drone_fixed_wing | 0.998 | 0.949 | 0.973 | 927 |
| drone_multirotor | 0.872 | 0.854 | 0.863 | 453 |
| aircraft_helicopter | 0.972 | 0.977 | 0.975 | 1005 |
| vehicle_road | 0.968 | 0.98 | 0.974 | 2130 |
| background_wind | 0.0 | 0.0 | 0.0 | 0 |

Gates 3-4 changed 69 synthetic test frames ({'gate3a': 30, 'gate4b': 39}) and 0 real ones ({}). Drone recall before / after the gates: synthetic 0.96 / 0.937, false drone frames 60 / 33.

Trained on synthetic data only and tested on the real recordings: drone recall 0.794, precision 0.108. This measures how far the synthesiser alone carries.

![confusion](confusion.png)

Model selection: real recordings are outnumbered by synthetic frames, so they get a sample weight chosen on a validation split of the training recordings (ESC-50 fold 4, Svanström clips 011-020), never on the test set. Chosen: **3.0**.

| real_weight | val_macro_f1 | val_drone_recall | val_drone_frames | val_false_drone_frames | val_non_drone_frames |
|---|---|---|---|---|---|
| 1.0 | 0.489 | 0.467 | 30 | 31 | 316 |
| 3.0 | 0.491 | 0.567 | 30 | 23 | 316 |
| 10.0 | 0.448 | 0.267 | 30 | 18 | 316 |
| 30.0 | 0.478 | 0.3 | 30 | 9 | 316 |

Gates 3-4 need an event's history: of the 132 real test clips with a frame, 43 have the 4 frames gate 3a needs and 15 span the 5 s gate 3b needs. The 5-10 s public clips are too short for them; on real passes of 20-60 s they apply.

## False drone alarms on real non-drone audio

5-fold cross-validation over all ESC-50 folds (2000 clips, 2.78 h): 79 frames called a drone, **28.4 per hour**, in 61 clips. Requiring 2 drone frames in the same 5-s clip leaves 12 clips (4.3 per hour); requiring 3 leaves 3 (1.1 per hour). Most frequent sources: {'church_bells': 11, 'washing_machine': 6, 'chainsaw': 6, 'cow': 6, 'helicopter': 6, 'insects': 6, 'airplane': 5, 'engine': 3, 'vacuum_cleaner': 3, 'sheep': 2}. ESC-50 is a library of loud, distinct sound events, much denser than a quiet coastline, so this is a pessimistic rate. It is still far from the plan's target of under one false alarm per node per day for single frames; module E's rule of two confirming nodes (plan §13.1) is what has to close the gap.

## Head 2: armed or loaded vs decoy or empty (synthetic only)

With the true class: accuracy 0.956, ROC-AUC 0.993 on 1380 frames. With the class from head 1: accuracy 0.939. Fixed-wing (Shahed-class vs Gerbera-class): 0.976 (AUC 1.0). Multirotor (loaded vs empty): 0.914 (AUC 0.965). Frames under 0.6 confidence are reported as `unknown`: 1% of them; on the rest accuracy is 0.961.

These numbers test the model against the same physics that generated its training data. They show the pipeline works and how it degrades with noise and speed; they do not show it would recognise a real Shahed.

![payload](payload_by_snr.png)

Engine speed (`est_rpm` = 60 x f0 at the source) against the synthetic truth:

| kind | frames | within_10pct | twice_too_high |
|---|---|---|---|
| shahed | 571 | 0.692 | 0.026 |
| gerbera | 356 | 0.817 | 0.025 |
| multirotor_loaded | 275 | 0.364 | 0.607 |
| multirotor_empty | 178 | 0.315 | 0.68 |

Fixed-wing engines: the node reports the shaft rate (lowest-fundamental rule). Multirotors: the shaft order is often too weak to hear, so the blade rate is reported and the estimate reads twice too high.

By radial speed (fixed-wing; Doppler shifts f0 by up to 15 %):

| radial_speed_mps | frames | accuracy |
|---|---|---|
| 0-10 | 225 | 0.969 |
| 10-25 | 300 | 0.96 |
| 25-40 | 254 | 0.992 |
| 40-60 | 148 | 0.993 |

By distance, and what gate 4a would add if the distance were known (WEAKNESSES W4):

| distance_m | frames | accuracy | accuracy_with_distance_known |
|---|---|---|---|
| 0-300 | 121 | 1.0 | 1.0 |
| 300-800 | 489 | 0.98 | 0.986 |
| 800-3000 | 317 | 0.962 | 0.968 |

## What the 23-byte frame costs

Macro-F1 of head 1 and accuracy of head 2 when the same models see the 23-byte frame, the same features before quantisation, or the full 1-s audio (128 log-mel statistics, plan §11.4 'Mode B'):

| input | real_test | synth_test | payload_accuracy |
|---|---|---|---|
| 23-byte frame | 0.579 | 0.948 | 0.956 |
| same features, not quantised | 0.595 | 0.955 | 0.948 |
| full audio (log-mel, 128 values) | 0.572 | 0.988 | 0.947 |

## End to end: detection by distance

Share of 1-s windows of synthetic test passes in which the node sends a frame and the cloud calls it a drone:

| kind | 17 m | 55 m | 173 m | 548 m | 1732 m |
|---|---|---|---|---|---|
| shahed |  |  | 0.956 | 0.961 | 0.83 |
| gerbera |  |  | 0.833 | 0.552 | 0.536 |
| multirotor | 0.671 | 0.437 | 0.164 | 0.0 |  |

![range](detection_by_distance.png)

Runtime 111 s.
