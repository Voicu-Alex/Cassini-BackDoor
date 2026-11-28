# Module C demo replay (written by `module_c/demo.py`)

Two synthetic passes over node AC-03 (Port of Constanța), 9 °C, 82 % humidity. Frames: `module_c/demo/`. Detections: `module_c/out/detections_demo.jsonl`.

| Pass | Frames sent | Class (majority) | Payload (majority) | Mean payload confidence | f0 observed -> source | Rule of decision 0014 |
|---|---|---|---|---|---|---|
| gerbera (7800 rpm, truth) | 15 | drone_fixed_wing (15/15) | unloaded_or_decoy (15/15) | 1.00 | 140.2 Hz -> 130.7 Hz (est. 7844 rpm) | Warning (yellow): decoy or empty drone |
| shahed (5800 rpm, truth) | 30 | drone_fixed_wing (30/30) | armed_or_loaded (30/30) | 1.00 | 217.1 Hz -> 193.8 Hz (est. 5814 rpm) | Alert (red): armed or loaded drone |

The alert level is Module E's decision (plan §13.1); the last column only applies the rule written in decision 0014 to Module C's output.

Example `detection` (first frame of the Shahed pass):

```json
{
 "msg_type": "detection",
 "node_id": "AC-03",
 "sensor": "acoustic",
 "t_utc": "2026-11-28T03:14:00.000000Z",
 "time_source": "gnss_pps",
 "node_pos": {
  "lat": 44.1733,
  "lon": 28.6383,
  "alt_m": 12.0,
  "hpe_m": 1.5
 },
 "gnss_status": {
  "fix": "3d",
  "sbas_egnos": true,
  "galileo_sats": 8,
  "osnma": "authenticated",
  "health": "ok"
 },
 "class": "drone_fixed_wing",
 "class_conf": 0.984,
 "bearing_deg": 92.0,
 "bearing_sigma_deg": 13.0,
 "elevation_deg": 14.0,
 "tdoa_ref": "evt-000042",
 "extra": {
  "f0_obs_hz": 217.1,
  "f0_dedoppler_hz": 217.1,
  "est_rpm": 6513,
  "c_sound_mps": 336.8,
  "thd_ratio": 0.978,
  "payload_assessment": {
   "status": "armed_or_loaded",
   "confidence": 0.999,
   "est_load_category": "heavy_warhead_40_50kg",
   "decoy_probability": 0.001
  }
 }
}
```
