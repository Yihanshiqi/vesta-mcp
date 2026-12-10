# VESTA-mcp

Python CLI for crystal structure inspection, format conversion, rendering, and modeling with VESTA, ASE, and pymatgen.

```powershell
uv sync --locked
uv run vesta-mcp doctor --json
uv run vesta-mcp inspect input.cif --json
uv run vesta-mcp convert input.cif output.vasp
uv run vesta-mcp render input.cif output.png --rotate-y 35 --scale 1.3
uv run vesta-mcp supercell input.cif output.xyz -s 2,2,1
uv run vesta-mcp slab input.cif POSCAR -m 1,1,1
uv run vesta-mcp vacuum POSCAR slab.cif -v 18
```

VESTA resolution starts with `--vesta`, then `VESTA_PATH`, then common installation paths including `D:\VESTA\VESTA.exe`, then system `PATH`. The first two accept an executable or installation directory. `doctor` reports the version when it can identify it from the executable.

Conversion runs VESTA in headless mode and requires a fresh, non-empty output. PNG rendering uses VESTA's GUI and requires an interactive desktop with OpenGL. A `.vesta` project can also serve as the render input. For modeling, use extended XYZ to carry lattice information. Vacuum specifies the total gap across both sides of the structure along the selected axis.

`vesta-mcp serve` is a placeholder until Phase 2A.

```powershell
uv run ruff check .
uv run pytest
```

See [PLAN.md](PLAN.md) for the roadmap and [PROGRESS.md](PROGRESS.md) for the Windows verification record.
