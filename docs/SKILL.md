# VESTA-mcp Agent Skill Guide

Concise operational guide for AI agents using **VESTA-mcp** to inspect, model, convert, and render crystal structures.

## 1. CLI vs. MCP Decision Rule

Use the entry point that minimizes parameter mistakes:

| Use Case | Prefer | Why |
| :--- | :--- | :--- |
| Health check, quick inspection, simple conversion, quick render | **CLI** (`uv run vesta-mcp ... --json`) | Fast, low-ceremony, easy to pipe or verify in shell. |
| 3×3 supercell matrices, slab cleavage (`layers` vs `min_slab_size`), fixed-pixel `width`/`height` renders, automated agent tool loops | **MCP** (`vesta_*` tools) | Strict Pydantic/JSON Schema validation catches type, range, and path errors before invoking VESTA. |
| Working in a tool-only agent without shell access | **MCP** | Complete coverage of all 7 capabilities over stdio. |

## 2. Standard Agent Workflow

1. **Check environment first** (once per session):
   - CLI: `uv run vesta-mcp doctor --json`
   - MCP: `vesta_doctor()`
   - If VESTA is not found, set `VESTA_PATH` to the executable or install folder (or pass `--vesta` in CLI).
2. **Inspect before modeling**:
   - CLI: `uv run vesta-mcp inspect <file> --json`
   - MCP: `vesta_inspect(input_path=...)`
   - Confirm `lattice` is non-null before running `supercell`, `slab`, or `vacuum`.
3. **Transform / Model**:
   - Supercell: `vesta-mcp supercell in.cif out.cif -s 2,2,1` or `vesta_build_supercell(scaling=[2, 2, 1])`
   - Slab: `vesta-mcp slab in.cif POSCAR -m 1,1,1 --min-slab 10 --min-vacuum 15` or `vesta_build_slab(miller=[1, 1, 1], layers=4)`
   - Vacuum: `vesta-mcp vacuum in.vasp out.cif -v 18 --axis 2` or `vesta_add_vacuum(vacuum=18.0, axis=2)`
4. **Convert / Stage `.vesta` if needed**:
   - CLI: `uv run vesta-mcp convert in.cif out.vesta --json`
   - MCP: `vesta_convert(input_path=..., output_path=..., output_format="vesta")`
5. **Render and visually verify**:
   - CLI: `uv run vesta-mcp render in.cif out.png --rotate-x 18 --rotate-y 28 --scale 0.6 --json`
   - MCP: `vesta_render(input_path=..., output_path=..., rotate_x=18, rotate_y=28, scale=0.6)`
   - Always inspect the rendered PNG (dimensions, centering, clipping, no blank screen).

## 3. Parameter & Pitfall Checklist

- **Never overwrite `input_path`**: Both CLI modeling/conversion and all MCP tools reject `output_path == input_path`. Always write to a distinct output file.
- **MCP path hygiene**: MCP tools reject `..`, `@`, NUL, device prefixes (`\\?\`, `\\.\`), reserved Windows names, and non-matching extensions (`.png` for `vesta_render`, `.{output_format}` for `vesta_convert`).
- **Strict JSON types in MCP**:
  - `scaling`: integer tuple `[2, 2, 1]` or 3×3 integer matrix `[[1,1,0],[-1,1,0],[0,0,1]]` (not strings, not booleans, non-singular).
  - `miller`: 3-integer tuple `[1, 1, 1]` (never `[0, 0, 0]`).
  - `vesta_build_slab`: pass **either** `min_slab_size` (Å) **or** `layers` (integer interplanar spacings), never both.
  - `vesta_render`: `rotate_x`/`rotate_y`/`rotate_z` must be in `[-360, 360]`, `scale > 0`; pass **both** `width` and `height` (`1..4096`) or omit both.
- **Periodic lattice requirement**: `supercell`, `slab`, and `vacuum` require a 3D periodic cell. Plain `.xyz` files have no lattice; convert to `.cif`/`.vasp` or use extended XYZ (`Lattice="..."`).
- **`vacuum` means total gap**: `vacuum=18` adds `9 Å` on each side and centers the atoms along `axis` (`0`=a, `1`=b, `2`=c).
- **Framing rotated renders**: At VESTA's default `scale=1.0`, rotated structures often clip at the viewport edge. Start with `scale=0.6` (adjust between `0.5` and `0.8`) when rotating.
- **Windows `-nogui` exit code `-1` / `4294967295`**: Normal on Windows; judge success by `ok: true` and `output_bytes > 0`, not raw `returncode`.
- **GUI/OpenGL requirement for rendering**: `render` requires an unlocked interactive desktop session with OpenGL. If running in headless CI or SSH/WSL without display, skip `render` and run `pytest -m "not live_vesta"`.
- **Process hygiene**: `vesta-mcp` reaps only the VESTA child PID it spawned. Never run broad `taskkill /IM VESTA.exe` commands that could destroy a user's interactive VESTA session.
