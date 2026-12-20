# VESTA-mcp Roadmap

## Phase 1: Environment, Core Engine & CLI
- Isolated `uv` environment (`.venv`, `uv.lock`) with MIT + NO CLAUDE License (MITNC-1.0), `mcp`, `ase`, `pymatgen`, `pytest`, `ruff`.
- `locator.py`: locate local VESTA binary and run headless connectivity check.
- `runner.py`:
  - `convert_structure`: headless `-nogui -i <in> -o <out>` (or `-save` for `.vesta`), validated by non-empty output file rather than exit code.
  - `render_image`: GUI `-open <file> -export_img <out.png> -close` with optional `.vesta` `SCENE` rotation/scale rewrite, PNG `IEND` + write-stability polling, PID-scoped termination, and temp cleanup.
- `modeling.py`: ASE/pymatgen structure inspection, supercell expansion, slab generation, and vacuum padding.
- `cli.py`: stdlib `argparse` `vesta-mcp` CLI (`doctor`, `inspect`, `convert`, `render`, `supercell`, `slab`, `vacuum`, `serve` placeholder) with `--json`.
- Acceptance: `uv run pytest` (unit + real local `VESTA.exe` conversion/render tests) and `uv run ruff check` pass cleanly.

## Phase 2: MCP Server (stdio)
- **2A** Implement `vesta-mcp serve` using FastMCP stdio. Reuse the Phase 1 doctor, inspect, convert, and render functions. Test tool schemas and full stdio calls.
- **2B** Expose supercell, slab, and vacuum through the same server. Test path validation, structured errors, and round trips with generated structures.

## Phase 3: Advanced Visualization & Editing
- Extended `.vesta` scene controls (projection, boundary box, polyhedra/bond styles, custom camera vectors, multi-view batch rendering).
- Structure editing helpers (strain, defect/substitution, adsorbate placement) built on ASE/pymatgen.
- Acceptance: automated regression suite covering style patching and structure transformations.

## Phase 4: Packaging, Docs & Release Readiness
- Client configuration templates (Cursor, Antigravity/Orca MCP).
- Cross-platform path handling notes (Windows/macOS/Linux), CI workflow, and release packaging checks.
- Acceptance: clean install from wheel/sdist, documented quickstart, zero untracked artifacts.
