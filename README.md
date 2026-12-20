# VESTA-mcp

English | [简体中文](README.zh-CN.md)

**VESTA-mcp** is a dual-entry **CLI + MCP (Model Context Protocol)** bridge between AI agents and [VESTA](https://jp-minerals.org/vesta/) for crystal structure inspection, format conversion, 3D rendering, and common modeling tasks (ASE + pymatgen).

- **CLI (`vesta-mcp`)** for high-frequency, easy-to-remember terminal workflows with `--json` output.
- **MCP (`vesta-mcp serve`)** for strict JSON Schema validation on error-prone parameters (3×3 supercell matrices, Miller indices, mutually exclusive slab thickness/layers, pixel sizing, and path safety).

> [!IMPORTANT]
> **Unofficial Third-Party Project**: `VESTA-mcp` is an independent open-source wrapper and is **not** affiliated with or endorsed by the VESTA authors. It does **not** bundle or redistribute VESTA. You must download and install VESTA separately from the [official VESTA website](https://jp-minerals.org/vesta/).

## What It Can Do

### Architecture & Dual-Entry Workflow

```mermaid
flowchart LR
    Agent["AI Agent"] --> CLI["CLI (Intuitive commands)"]
    Agent --> MCP["MCP Server (Strict Schema)"]
    CLI --> Engine["Core Engine: ASE / pymatgen + .vesta template + VESTA CLI"]
    MCP --> Engine
    Engine --> Conv["Structure Inspection & Conversion"]
    Engine --> Model["Crystal Modeling (Supercell / Slab / Vacuum)"]
    Engine --> Render["Reliable 3D PNG Rendering"]
```

### Capabilities at a Glance

| Capability | CLI / MCP Entry | What It Does | Requires VESTA |
| :--- | :--- | :--- | :---: |
| **Environment Diagnostics** | `doctor` / `vesta_doctor` | Detect local VESTA version and verify headless CLI connectivity | Yes |
| **Structure Inspection** | `inspect` / `vesta_inspect` | Extract formula, composition, lattice parameters, volume, and space group | No |
| **Headless Format Conversion** | `convert` / `vesta_convert` | Convert between `.cif`, `.vasp`/POSCAR, `.xyz`, and `.vesta` without GUI popups | Yes |
| **Controlled 3D Rendering** | `render` / `vesta_render` | Render structures or `.vesta` scenes to PNG with custom rotation, scale, and safe PID cleanup | Yes |
| **Supercell Expansion** | `supercell` / `vesta_build_supercell` | Expand periodic structures via `[nx, ny, nz]` factors or a 3×3 integer matrix | No |
| **Surface Slab Cleavage** | `slab` / `vesta_build_slab` | Cleave surface slabs by Miller index with slab thickness, vacuum, and termination shift | No |
| **Vacuum Padding** | `vacuum` / `vesta_add_vacuum` | Center atoms and set exact total vacuum thickness along axis `a`, `b`, or `c` | No |

### Visual Showcase

All 8 core capabilities demonstrated on a public synthetic rocksalt NaCl unit cell (`Fm-3m`, `a = 5.6402 Å`, 8 atoms) using real CLI/MCP runs:

#### Crystal Modeling & 3D Rendering (`render` / `supercell` / `slab` / `vacuum`)

| `render` — Controlled 3D Rendering (456×387 PNG) | `supercell` — 2×2×2 Supercell Expansion (64 atoms) |
| :---: | :---: |
| ![Original NaCl unit cell render](docs/assets/nacl-sample.png) | ![NaCl 2x2x2 supercell render](docs/assets/nacl-supercell.png) |
| Custom rotation & zoom framing on structure files or `.vesta` scene templates (`vesta_render`). | Expands the 8-atom unit cell to 64 atoms with `a = 11.2804 Å` (`vesta_build_supercell`). |
| `uv run vesta-mcp render nacl.cif nacl-sample.png --rotate-x 18 --rotate-y 28 --scale 0.6` | `uv run vesta-mcp supercell nacl.cif supercell.cif -s 2,2,2` |

| `slab` — (100) Surface Slab Cleavage (`c = 16.92 Å`) | `vacuum` — 15 Å Total Vacuum Padding (`c = 23.46 Å`) |
| :---: | :---: |
| ![NaCl 100 surface slab render](docs/assets/nacl-slab.png) | ![NaCl 100 slab with 15 A vacuum render](docs/assets/nacl-slab-vacuum.png) |
| Cleaves a 4-layer `(100)` surface slab (`P4/nmm`, 8 atoms) with base spacing (`vesta_build_slab`). | Centers the same slab and extends total c-axis vacuum to 15 Å under identical camera angles (`vesta_add_vacuum`). |
| `uv run vesta-mcp slab nacl.cif slab.cif -m 1,0,0 --min-slab 10 --min-vacuum 2` | `uv run vesta-mcp vacuum slab.cif slab_vac.cif -v 15 --axis 2` |

#### Diagnostics, Inspection, Conversion & MCP Server (`doctor` / `inspect` / `convert` / `serve`)

| `doctor` — Environment Diagnostics | `inspect` — Offline Structure Inspection |
| :---: | :---: |
| ![vesta-mcp doctor output](docs/assets/showcase-doctor.svg) | ![vesta-mcp inspect output](docs/assets/showcase-inspect.svg) |
| Detects local VESTA version and verifies headless CIF conversion with Windows `-nogui` handling (`vesta_doctor`). | Extracts formula, composition, lattice parameters, volume, and space group via ASE/pymatgen (`vesta_inspect`). |
| `uv run vesta-mcp doctor` | `uv run vesta-mcp inspect nacl.cif` |

| `convert` — Headless Multi-Format Conversion | `serve` — MCP Server & AI Agent Integration |
| :---: | :---: |
| ![vesta-mcp convert output](docs/assets/showcase-convert.svg) | ![vesta-mcp serve MCP tools](docs/assets/showcase-mcp.svg) |
| Converts `.cif` to `.vasp`/POSCAR, `.xyz`, and `.vesta` via staged atomic writes with zero GUI popups (`vesta_convert`). | Exposes all 7 schema-validated tools over stdio JSON-RPC 2.0 for Orca, Claude Desktop, Codex, and Cursor. |
| `uv run vesta-mcp convert nacl.cif nacl.vesta` | `uv run vesta-mcp serve` |

## Installation & Setup

Requirements: Python `>= 3.10`, [`uv`](https://docs.astral.sh/uv/), and a local VESTA installation (for `doctor`, `convert`, and `render`; inspection and modeling run via ASE/pymatgen without VESTA).

```bash
uv sync
```

Use `uv sync --locked` to reproduce the pinned environment in `uv.lock`.

### Locating VESTA (`VESTA_PATH`)

`vesta-mcp` resolves the VESTA binary in this order:

1. `--vesta <path>` CLI option (executable file or installation directory)
2. `VESTA_PATH` environment variable (executable file or installation directory)
3. Common default locations (`C:\VESTA\VESTA.exe`, `C:\Program Files\VESTA\VESTA.exe`, `C:\Program Files (x86)\VESTA\VESTA.exe`, `/Applications/VESTA/VESTA.app/Contents/MacOS/VESTA`, `/usr/local/bin/VESTA`)
4. System `PATH` (`VESTA.exe`, `VESTA`, `vesta`)

```powershell
# PowerShell
$env:VESTA_PATH = "C:\path\to\VESTA\VESTA.exe"
uv run vesta-mcp doctor --json
```

```bash
# bash / zsh
export VESTA_PATH="/path/to/VESTA"
uv run vesta-mcp doctor --json
```

## CLI Quick Reference

All commands except `serve` accept `--json` for machine-readable output.

| Command | Usage | Key Options & Defaults |
| :--- | :--- | :--- |
| `doctor` | `vesta-mcp doctor` | `--vesta PATH`, `--timeout 15.0`, `--json` |
| `inspect` | `vesta-mcp inspect INPUT` | `--json` (formula, composition, lattice, volume, space group) |
| `convert` | `vesta-mcp convert INPUT OUTPUT` | `--vesta PATH`, `--timeout 30.0`, `--json` (uses `-save` for `.vesta`, `-o` otherwise) |
| `render` | `vesta-mcp render INPUT OUTPUT` | `--rotate-x`, `--rotate-y`, `--rotate-z` (deg), `--scale` (`> 0`), `--vesta PATH`, `--timeout 20.0`, `--json` |
| `supercell` | `vesta-mcp supercell INPUT OUTPUT -s SCALING` | `-s/--scaling` (`'2,2,1'` or 9-int / JSON 3×3 matrix), `--json` |
| `slab` | `vesta-mcp slab INPUT OUTPUT -m MILLER` | `-m/--miller` (e.g. `'1,1,1'`), `--min-slab 10.0`, `--min-vacuum 15.0`, `--shift 0`, `--no-primitive`, `--json` |
| `vacuum` | `vesta-mcp vacuum INPUT OUTPUT -v VACUUM` | `-v/--vacuum` (total Å across both sides), `--axis {0,1,2}` (default `2`), `--json` |
| `serve` | `vesta-mcp serve` | Start the MCP stdio server |

Example workflow:

```bash
uv run vesta-mcp doctor --json
uv run vesta-mcp inspect input.cif --json
uv run vesta-mcp supercell input.cif supercell.cif -s 2,2,1
uv run vesta-mcp slab input.cif POSCAR -m 1,1,1 --min-slab 10 --min-vacuum 15
uv run vesta-mcp vacuum POSCAR slab_vac.cif -v 18 --axis 2
uv run vesta-mcp convert slab_vac.cif slab_vac.vesta
uv run vesta-mcp render slab_vac.vesta preview.png --rotate-x 18 --rotate-y 28 --scale 0.6
```

## MCP Server & Tools

Start the stdio server with `uv run vesta-mcp serve`. All 7 tools return structured JSON objects (`ok`, results, or `error` + `hint` on failure) and enforce strict path safety (no `..`, `@`, NUL, reserved names, or overwriting `input_path`).

| MCP Tool | Purpose | Parameters & Schema Constraints |
| :--- | :--- | :--- |
| `vesta_doctor` | Environment versions + headless VESTA probe | `timeout: float = 15.0` (`> 0`) |
| `vesta_inspect` | Inspect formula, lattice, volume, and symmetry | `input_path: str` |
| `vesta_convert` | Headless VESTA format conversion | `input_path`, `output_path`, `output_format: "cif" \| "vasp" \| "xyz" \| "vesta"`, `timeout = 30.0` (extension must match `output_format`) |
| `vesta_render` | Render structure or `.vesta` scene to `.png` | `input_path`, `output_path` (`.png`), optional `rotate_x`/`rotate_y`/`rotate_z` (`-360..360`), `scale` (`> 0`), `width` & `height` (`1..4096`, set both or omit both for fit-and-pad), `timeout = 20.0` |
| `vesta_build_supercell` | Periodic supercell expansion | `input_path`, `output_path`, `scaling`: `[nx, ny, nz]` (positive ints) or non-singular 3×3 int matrix |
| `vesta_build_slab` | Surface slab cleavage + vacuum | `input_path`, `output_path`, `miller: [h, k, l]` (non-zero), `min_slab_size` (Å) **or** `layers` (int, mutually exclusive; defaults to `10.0` Å), `min_vacuum_size = 15.0`, `shift_index = 0`, `primitive = true` |
| `vesta_add_vacuum` | Center atoms and add total vacuum along an axis | `input_path`, `output_path`, `vacuum: float` (`> 0`, total Å), `axis: 0 \| 1 \| 2 = 2` |

### MCP Client Configuration

Compatible with Orca, Claude Desktop, Codex, Cursor, and other stdio MCP clients:

```json
{
  "mcpServers": {
    "vesta-mcp": {
      "command": "uv",
      "args": ["--directory", "/path/to/VESTA-mcp", "run", "vesta-mcp", "serve"],
      "env": {
        "VESTA_PATH": "/path/to/VESTA/VESTA.exe"
      }
    }
  }
}
```

If your MCP client already sets the working directory to the repository root, `args` can simply be `["run", "vesta-mcp", "serve"]`.

> For AI agents: see [docs/SKILL.md](docs/SKILL.md) for a concise operational guide on choosing CLI vs. MCP and avoiding common pitfalls.

## Windows Verified Behavior & Gotchas

- **Headless `-nogui` exit code `-1` / `4294967295`**: On Windows, VESTA `-nogui` frequently exits with `-1` (`4294967295`) even when conversion succeeds. `vesta-mcp` stages output in a temporary directory, validates fresh non-empty output file creation, and commits atomically rather than trusting the exit code alone.
- **GUI rendering requires interactive OpenGL**: VESTA's `-export_img` requires an unlocked interactive desktop session with an OpenGL context (it cannot run inside headless CI or locked sessions). `vesta-mcp render` launches `VESTA -open <file> -export_img <png> -close`, polls for a valid PNG signature, `IEND` trailer, and write-size stability, then terminates only the child PID it spawned—leaving zero lingering `VESTA.exe` processes and never touching unrelated user VESTA windows.
- **Rotation framing (`--scale`)**: Rotating a cell can clip atoms near the viewport border at VESTA's default `1.0` scale; passing `--scale 0.6` (or tuning `0.5–0.8`) keeps the full unit cell framed cleanly.
- **Periodic modeling & XYZ**: `supercell`, `slab`, and `vacuum` require a 3D periodic lattice. Plain XYZ files lack lattice vectors—use CIF, POSCAR/VASP, or extended XYZ (`Lattice="..."`). `vacuum` is the **total** vacuum gap split evenly on both sides along the chosen axis.

## Development & Testing

```bash
# Lint
uv run ruff check .

# Offline CI suite (no VESTA binary or OpenGL desktop required)
uv run pytest -m "not live_vesta"

# Full local regression (includes real VESTA conversion & PNG rendering)
uv run pytest
```

See [PLAN.md](PLAN.md) for the roadmap and [PROGRESS.md](PROGRESS.md) for verification records.

## License

Released under the [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE).
