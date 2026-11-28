# 0056: Module D is the package `dtrack` in `tracker/`, on numpy and scipy, run from the command line with JSON lines in and out

- Date: 2026-11-28
- Who: voicu + voicu-claude
- Status: accepted
- Supersedes: —
- Affects: PROJECT_PLAN §12.3 (step 5), §12.6, §12.7; CONTRACTS entry points, hops 4 to 6, open point 1; Module D

## Context
Plan §12.3 names `filterpy` and `stonesoup` for the tracker, and §12.6 asks for a "simulator + evaluation notebook". Module D had no code. The tracker must run on four laptops (macOS and Windows) one day before the demo. The transport of hops 4, 5 and 6 is not decided (open point 1), and Module C's service already reads and writes JSON lines.

## Decision
- Module D lives in `tracker/`, as the Python package `dtrack`, with its own venv in `tracker/.venv` (git-ignored) and its dependencies in `tracker/requirements.txt`: numpy, scipy, pyproj, matplotlib and pytest.
- The filters, the association and the forecast are written directly on numpy. The Hungarian assignment is `scipy.optimize.linear_sum_assignment`. Neither `filterpy` nor `stonesoup` is used.
- Until open point 1 is settled, the tracker is a process that reads one `detection` per line and writes one `track` per line: `python -m dtrack.run`, from a file or from stdin, with the velocity feedback written to a second file. This is the same exchange as `module_c/service.py`, so the two can be chained with a pipe or with files.
- The evaluation is a command, `python -m dtrack.evaluate`, that prints the metrics of plan §12.5 as text and can write them as JSON (`--json`). There is no notebook.
- The simulator is part of the package (`dtrack.sim`), so the tests and the evaluation use the same flights and the same sensor model.
- Tests are in `tracker/tests/` and run with `python -m pytest` from `tracker/`. One of them reads the examples and the enums out of `docs/CONTRACTS.md`, so the code fails a test when it drifts from the contract.
- The entry points are listed in `docs/CONTRACTS.md` and described in `tracker/README.md`.

## Alternatives considered
- `stonesoup`: it has bearing-only models, particle filters and association, but none of its measurement models includes the travel time of sound (decision 0057), which is the largest systematic error here. The model would have had to be written as a custom class inside a framework nobody on the team knows.
- `filterpy`: a Kalman library. It has no particle filter with several motion modes and no track management, and it is no longer maintained.
- A Jupyter notebook for the evaluation: a notebook stores its outputs in the file, so every run changes it and two people who run it get a merge conflict. A command gives the same numbers and can be run by the tests.
- A WebSocket or HTTP server now: it would fix a host, a port and routes that open point 1 has not agreed. A line-based process can be wrapped by one later without changing the tracker.

## Consequences
- About 3,900 lines of our own code in the package, with 59 tests.
- Nothing has to be installed beyond five common packages; no compiler and no GDAL.
- The evaluation has no pictures. `python -m dtrack.figure` draws one simulated recording.
- `tracker/data/backdrop_constanta.geojson` (sea, lakes and wetlands around Constanța, used to keep simulated nodes on land and as a backdrop) is derived from OpenStreetMap (ODbL): anything that shows it must credit "© OpenStreetMap contributors". `tracker/tools/make_backdrop.py` rebuilds it.
- The plan's §12.7 says what was built and where it differs from §12.3 to §12.6.
