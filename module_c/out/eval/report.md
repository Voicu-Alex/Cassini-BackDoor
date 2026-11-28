# Module C2/C3 evaluation (written by `module_c/build.py`)

Trained 2026-11-28T14:39:50Z. Numbers below are measured, not typed in; rerun the script to reproduce them.

## Data

| Source | Windows (1 s) | Frames sent by the node (gates 1-2) |
|---|---|---|
| esc50/test | 2000 | 282 |
| esc50/train | 8000 | 1039 |
| svanstrom/test | 300 | 117 |
| svanstrom/train | 600 | 162 |
| synth/test | 7200 | 4523 |
| synth/train | 17280 | 11472 |

Real recordings: ESC-50 (folds 1-4 train, 5 test) and the Svanström outdoor clips (001-020 train, 021-030 test). Synthetic events: physics synthesiser, test events from other seeds. Fixed-wing drones and every payload label exist only in synthetic data.

## Head 1: what made the sound

Real recordings never seen in training: macro-F1 0.592 over the classes they contain (no real fixed-wing drone exists). Drone recall 0.529 on 34 real drone frames (Svanström multirotors); 27 of 365 non-drone frames called a drone.

| class | precision | recall | f1 | frames |
|---|---|---|---|---|
| drone_fixed_wing | 0.0 | 0.0 | 0.0 | 0 |
| drone_multirotor | 0.462 | 0.529 | 0.493 | 34 |
| aircraft_helicopter | 0.778 | 0.74 | 0.759 | 104 |
| vehicle_road | 0.436 | 0.27 | 0.333 | 63 |
| background_wind | 0.75 | 0.818 | 0.783 | 198 |

Synthetic test: macro-F1 0.956, drone recall 0.949 on 1388 frames.

| class | precision | recall | f1 | frames |
|---|---|---|---|---|
| drone_fixed_wing | 0.989 | 0.967 | 0.978 | 927 |
| drone_multirotor | 0.905 | 0.872 | 0.888 | 461 |
| aircraft_helicopter | 0.978 | 0.982 | 0.98 | 1005 |
| vehicle_road | 0.975 | 0.978 | 0.976 | 2130 |
| background_wind | 0.0 | 0.0 | 0.0 | 0 |

Gates 3-4 changed 70 synthetic test frames ({'gate3a': 32, 'gate4b': 38}) and 0 real ones ({}). Drone recall before / after the gates: synthetic 0.965 / 0.949, false drone frames 70 / 33.

Trained on synthetic data only and tested on the real recordings: drone recall 0.676, precision 0.1. This measures how far the synthesiser alone carries.

![confusion](confusion.png)

## False drone alarms on real non-drone audio

5-fold cross-validation over all ESC-50 folds (2000 clips, 2.78 h): 91 frames called a drone, **32.8 per hour**, in 63 clips. Requiring 2 drone frames in the same 5-s clip leaves 20 clips (7.2 per hour); requiring 3 leaves 7 (2.5 per hour). Most frequent sources: {'church_bells': 12, 'insects': 9, 'chainsaw': 8, 'cow': 8, 'airplane': 7, 'washing_machine': 3, 'engine': 2, 'mouse_click': 2, 'helicopter': 2, 'car_horn': 2}. ESC-50 is a library of loud, distinct sound events, much denser than a quiet coastline, so this is a pessimistic rate. It is still far from the plan's target of under one false alarm per node per day for single frames; module E's rule of two confirming nodes (plan §13.1) is what has to close the gap.

## Head 2: armed or loaded vs decoy or empty (synthetic only)

With the true class: accuracy 0.942, ROC-AUC 0.99 on 1388 frames. With the class from head 1: accuracy 0.941. Fixed-wing (Shahed-class vs Gerbera-class): 0.96 (AUC 0.999). Multirotor (loaded vs empty): 0.905 (AUC 0.96). Frames under 0.6 confidence are reported as `unknown`: 2% of them; on the rest accuracy is 0.954.

These numbers test the model against the same physics that generated its training data. They show the pipeline works and how it degrades with noise and speed; they do not show it would recognise a real Shahed.

![payload](payload_by_snr.png)

By radial speed (fixed-wing; Doppler shifts f0 by up to 15 %):

| radial_speed_mps | frames | accuracy |
|---|---|---|
| 0-10 | 225 | 0.96 |
| 10-25 | 300 | 0.943 |
| 25-40 | 254 | 0.961 |
| 40-60 | 148 | 0.993 |

By distance, and what gate 4a would add if the distance were known (WEAKNESSES W4):

| distance_m | frames | accuracy | accuracy_with_distance_known |
|---|---|---|---|
| 0-300 | 121 | 1.0 | 1.0 |
| 300-800 | 489 | 0.969 | 0.973 |
| 800-3000 | 317 | 0.931 | 0.962 |

## What the 23-byte frame costs

Macro-F1 of head 1 and accuracy of head 2 when the same models see the 23-byte frame, the same features before quantisation, or the full 1-s audio (128 log-mel statistics, plan §11.4 'Mode B'):

| input | real_test | synth_test | payload_accuracy |
|---|---|---|---|
| 23-byte frame | 0.592 | 0.951 | 0.942 |
| same features, not quantised | 0.584 | 0.955 | 0.96 |
| full audio (log-mel, 128 values) | 0.589 | 0.99 | 0.945 |

## End to end: detection by distance

Share of 1-s windows of synthetic test passes in which the node sends a frame and the cloud calls it a drone:

| kind | 17 m | 55 m | 173 m | 548 m | 1732 m |
|---|---|---|---|---|---|
| shahed |  |  | 1.0 | 0.945 | 0.837 |
| gerbera |  |  | 0.883 | 0.554 | 0.536 |
| multirotor | 0.667 | 0.447 | 0.174 | 0.111 |  |

![range](detection_by_distance.png)

Runtime 68 s.
