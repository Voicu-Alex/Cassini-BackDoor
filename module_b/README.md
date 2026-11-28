# Module B: Edge Hardware Node, 23-Byte Kinéis Uplink & TDOA Verification (Ciobo)

Configures the convertible Ground Mast / Offshore Spar Buoy acoustic and environmental sensor node (`ATmega328P` + Grove Beginner Kit / Unitary PCB + Kinéis KIM1 + Galileo 1PPS/OSNMA + `HydroKeel` wave/current harvester), encodes the 23-byte (184-bit) frame defined in `docs/CONTRACTS.md`, decodes it on Verhaert Connect (`ABCL Converter.json`), and verifies all 5 Outside-Judge checks (`PROJECT_PLAN.md §10.7`, `§15`).

## Run (from the repo root)
```bash
python -I module_b/selftest.py
python -I module_b/build.py
python -I module_c/service.py --stdin < module_b/out/serial_demo_stream.txt
```

## Files
| File | Purpose |
|---|---|
| `HARDWARE_DEVICE_PLAN.md` | Full hardware engineering specification: pinout, Grove vs. Unitary PCB pruning (€191 Ground / €245.65 `HydroKeel` Buoy), 5-state firmware machine, `LiFePO4` + Solar + `HydroKeel` 24-hour energy budget, EW jamming cutoff & link-budget proof, and cross-module specifications |
| `Cassini_Drone_Node/Cassini_Drone_Node.ino` | Compilable Arduino (`ATmega328P`) firmware implementing Gates 1–2, Galileo 1PPS ISR (`D2`), `A0` jamming injection, power-gated Kinéis KIM1 (`D4`), bit-exact 23-byte packer, and live USB Serial bridge |
| `Cassini_Drone_Node/KIM_Arduino_Library.h/.cpp` | Kinéis KIM1 driver library (`D4` ON/OFF, `D3` INT, `D7/D8` UART 9600 bps) |
| `ABCL Converter.json` | AllThingsTalk / Verhaert Connect MQTT binary payload decoder covering all 23 bytes (184 bits) |
| `selftest.py` | 500-trial bit-exact C++/Python codec parity test, ABCL 23-byte coverage test, Gate 1–2 + `HydroKeel` rejection test, and TDOA solver check |
| `build.py` | Reproducible Outside-Judge runner writing `out/report.md`, `out/metrics.json`, `out/error_budget_and_tdoa.png`, and `out/serial_demo_stream.txt` |
