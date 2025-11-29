# TimeToClimb — Wing sizing for best climb-time

A small, testable Python package that finds a wing planform area which minimizes time-to-climb under simple physics and design constraints. The optimizer runs conservative performance estimates and returns a fact sheet with inputs, the recommended wing area (if feasible), and a performance matrix (L/D, SFC, takeoff speed/run, wing loading, etc.). If no feasible design is found within search bounds the optimizer will try mitigations and provide actionable suggestions.

This README is written for engineers and contributors who want to understand the code layout, run the tool, and extend it.

Quick summary
-------------
- Purpose: early-stage conceptual wing sizing targeted at minimizing time-to-climb.
- Inputs: JSON file containing aircraft component areas, engine thrust, masses, and basic aerodynamic parameters (see `data/samples/sample_input.json`).
- Outputs: CLI fact sheet printed to stdout with inputs, recommended wing area, performance matrix and diagnostics.

Project layout (important files)
--------------------------------
Top-level package: `wing_sizing/`
- `__main__.py`      — small entry that ties CLI to the package
- `cli.py`           — command-line interface and fact-sheet formatting
- `io.py`            — input parsing and sample input helpers
- `types.py`         — dataclasses: `AircraftInputs`, `SizingResult`, etc.
- `constants.py`     — physical constants and unit helpers (English units)
- `utils.py`         — validation and small utility helpers
- `models.py`        — geometric helpers and `AircraftModel` with `structural_check`
- `propulsion.py`    — engine thrust model and altitude lapse
- `aero.py`          — lift/drag helper utilities (CL, total_drag)
- `performance.py`   — climb-rate, L/D, ISA atmosphere, takeoff and other performance helpers
- `optimizer.py`     — grid scan and progressive optimization logic (returns `SizingResult`)

Other top-level files
- `data/samples/sample_input.json` — runnable example input
- `README.md`        — this file
- `pyproject.toml`   — project metadata / dependencies

Key design notes
----------------
- Units: Most of the code uses English engineering units (ft, lbs, slug/ft^3) in the optimizer and performance routines. There are sections with SI helpers; be careful when modifying or adding functions — document the units.
- Simplicity-first: models are intentionally simplified and conservative (not certification grade). The code favors readability and testability.
- Error handling: Infeasible designs return a large penalty climb_time rather than exceptions so the optimizer can still compare candidates and propose mitigations.

Quick start (run locally)
-------------------------
1) Create and activate your virtual environment (Windows PowerShell example):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -U pip
pip install -r requirements.txt || pip install .
```

Note: this repo uses a minimal stdlib-only implementation; `pip install -r requirements.txt` may not be required.

2) Run the tool with the packaged sample input:

```powershell
python -m wing_sizing
```

3) Run a scan with explicit bounds:

```powershell
python -m wing_sizing --input data/samples/sample_input.json --min-S 20 --max-S 200 --step 10
```

If you installed the package into the venv you can run `python -m wing_sizing` from the repo root as shown above.

Configuration & inputs
----------------------
- The primary input is a JSON file matching the `AircraftInputs` dataclass in `wing_sizing/types.py`.
- See `data/samples/sample_input.json` for an example. Typical fields:
  - fuselage_sf, nacelle_sf, nacelle_count, vert_tail_sf, horiz_tail_sf
  - engine_thrust (per engine, static), engine_count
  - weight (lbs), climb_from, climb_to, climb_speed
  - Cd0, k, CL_max, sfc, aspect_ratio, max_wing_area

If you change JSON structure, update `wing_sizing/io.py` and `wing_sizing/types.py` accordingly.

Developer guide
---------------
- Where to look to change behavior:
  - Performance model: `wing_sizing/performance.py` (ISA, skin friction, power_required, estimate_climb_time).
  - Geometry & structure: `wing_sizing/models.py` (wetted area, `structural_check`).
  - Optimization strategy: `wing_sizing/optimizer.py` (grid scan, `progressive_optimize`, heuristics and penalties).
  - CLI & I/O: `wing_sizing/cli.py` and `wing_sizing/io.py`.

- Adding features:
  1. Add or update dataclass fields in `types.py`.
  2. Add parsing code in `io.py` to convert new JSON fields.
  3. Implement new model logic in `performance.py` or `models.py` and write unit tests.

Testing
-------
- There are no formal tests in the repository by default. Recommended small checks:
  - Unit test the performance helpers (Reynolds, skin friction, power_required).
  - Test `estimate_climb_time` with a few representative `AircraftInputs` fixtures (nominal, low thrust, heavy payload).

Example quick test (Python REPL):

```python
from wing_sizing.io import read_input
from wing_sizing.optimizer import scan_wing_area
inputs = read_input('data/samples/sample_input.json')
results = scan_wing_area(inputs, wing_area_range=(20,200), step=10)
print(results[0])
```

Coding conventions
------------------
- Keep functions small and well-documented with docstrings including units.
- Prefer clarity over clever optimizations; this is a conceptual tool.
- Document unit expectations at function boundaries, especially in `performance.py` where multiple unit systems appear.

Common extension ideas
----------------------
- Replace the simple thrust model with an engine model that includes altitude/throttle/bleed effects.
- Improve structural checks with load-case evaluation and simple material models.
- Add mission-level fuel burn and weight-trimming across climb segments.
- Add unit tests and CI configuration to run them on push.

Troubleshooting notes
---------------------
- If you hit syntax problems related to accidental Markdown/codefence insertion in Python files, open the top of the file and remove leading triple-backticks or C-style comments (`//`).
- If you see unit-mismatch errors consult the docstrings in `performance.py` and `models.py` — some helpers expect English units, others are SI.

Contributing
------------
Contributions are welcome. Suggested workflow:
1. Fork the repo and create a feature branch.
2. Add unit tests for any new behavior.
3. Open a pull request with a clear description of the change and any unit/unit-system considerations.

License
-------
This project does not include an explicit license file in the repository. Add a `LICENSE` file if you plan to share it publicly.

Contact / next steps
--------------------
If you'd like, I can:
- Add a small test suite and a `requirements.txt` or `pyproject` dev extras for running tests, or
- Add a CONTRIBUTING.md with development rules and commit hooks.


-- end of developer README
