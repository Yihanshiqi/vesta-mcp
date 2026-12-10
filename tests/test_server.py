"""Exercise tool discovery, validation and calls through the real stdio CLI."""

import logging
import os
import sys
from pathlib import Path

import anyio
import pytest
from ase.build import bulk
from ase.io import write
from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from PIL import Image

from vesta_mcp.locator import find_vesta


@pytest.mark.parametrize(
    "live", [False, pytest.param(True, marks=pytest.mark.live_vesta)], ids=["offline", "live"]
)
def test_server_stdio(
    tmp_path: Path, live: bool, request: pytest.FixtureRequest, caplog: pytest.LogCaptureFixture
) -> None:
    if live:
        request.getfixturevalue("requires_vesta")
    source = tmp_path / "silicon.cif"
    write(source, bulk("Si", "diamond", a=5.43, cubic=True))

    async def exercise() -> None:
        env = {key: os.environ[key] for key in ("VESTA_PATH", "DISPLAY") if key in os.environ}
        if not live:
            env["VESTA_PATH"] = str(tmp_path / "missing.exe")
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "vesta_mcp.cli", "serve"],
            env=env,
        )
        async with (
            stdio_client(params) as (reader, writer),
            ClientSession(reader, writer) as session,
        ):
            await session.initialize()
            tools = {tool.name: tool.input_schema for tool in (await session.list_tools()).tools}
            assert set(tools) == {
                "vesta_doctor",
                "vesta_inspect",
                "vesta_convert",
                "vesta_render",
                "vesta_build_supercell",
                "vesta_build_slab",
                "vesta_add_vacuum",
            }
            assert tools["vesta_convert"]["properties"]["output_format"]["enum"] == [
                "cif",
                "vasp",
                "xyz",
                "vesta",
            ]

            async def call(tool, **arguments):
                response = await session.call_tool(tool, arguments=arguments)
                assert not response.is_error, response.content
                assert response.structured_content is not None
                return response.structured_content

            doctor = await call("vesta_doctor")
            assert doctor["python"] and doctor["ase"] and doctor["pymatgen"]
            assert "OpenGL" in doctor["platform_hint"]

            args = {"input_path": str(source)}
            inspected = await call("vesta_inspect", **args)
            assert inspected["composition"] == {"Si": 8}
            assert inspected["lattice"]["a"] == 5.43

            for invalid, parameter in [
                ({"miller": [1, 0]}, "miller"),
                ({"miller": [1, 0, 0], "layers": 0}, "layers"),
                ({"miller": [1, 0, 0], "min_vacuum_size": -1}, "min_vacuum_size"),
            ]:
                response = await session.call_tool(
                    "vesta_build_slab",
                    arguments={
                        **args,
                        "output_path": str(tmp_path / "unused.cif"),
                        **invalid,
                    },
                )
                assert response.is_error and parameter in response.content[0].text

            for tool, invalid, parameter in [
                ("vesta_convert", {"output_format": "exe"}, "output_format"),
                ("vesta_render", {"rotate_z": 361}, "rotate_z"),
                ("vesta_render", {"width": 0}, "width"),
                ("vesta_render", {"scale": 0}, "scale"),
                ("vesta_build_supercell", {"scaling": [[1, 0], [0, 1]]}, "scaling"),
                ("vesta_add_vacuum", {"vacuum": 2, "axis": True}, "axis"),
            ]:
                response = await session.call_tool(
                    tool,
                    arguments={**args, "output_path": str(tmp_path / "unused"), **invalid},
                )
                assert response.is_error and parameter in response.content[0].text

            for invalid in (" ", str(tmp_path / ".." / source.name), "missing.cif"):
                error = await call("vesta_inspect", input_path=invalid)
                assert error["ok"] is False and "input_path" in error["error"]

            error = await call(
                "vesta_build_supercell",
                **args,
                output_path=str(source),
                scaling=[2, 1, 1],
            )
            assert error["ok"] is False and "output_path" in error["error"]
            supercell = await call(
                "vesta_build_supercell",
                **args,
                output_path=str(tmp_path / "results" / "supercell.cif"),
                scaling=[[2, 0, 0], [0, 1, 0], [0, 0, 1]],
            )
            assert supercell["final_atoms"] == 16
            slab = await call(
                "vesta_build_slab",
                **args,
                output_path=str(tmp_path / "slab.cif"),
                miller=[1, 0, 0],
                layers=2,
            )
            assert slab["ok"] and slab["min_slab_size"] == 10.86
            padded = await call(
                "vesta_add_vacuum",
                input_path=slab["output_path"],
                output_path=str(tmp_path / "vacuum.cif"),
                vacuum=20,
                axis=2,
            )
            assert padded["ok"] and padded["num_atoms"] == slab["num_atoms"]

            if not live:
                assert not doctor["ok"] and "VESTA_PATH" in doctor["error"]
                return
            assert doctor["ok"] and doctor["executable"] == str(find_vesta())
            converted = await call(
                "vesta_convert",
                **args,
                output_path=str(tmp_path / "silicon.vesta"),
                output_format="vesta",
            )
            assert converted["ok"] and converted["output_bytes"] > 0
            if converted["returncode"] in (-1, 4294967295):
                assert "fresh nonempty output" in converted["exit_code_hint"]
            if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
                return
            png = tmp_path / "silicon.png"
            rendered = await call(
                "vesta_render",
                input_path=converted["output_path"],
                output_path=str(png),
                rotate_x=30,
                scale=1.2,
                width=320,
                height=240,
            )
            assert rendered["ok"], rendered
            assert rendered["output_bytes"] == png.stat().st_size
            with Image.open(png) as image:
                assert image.size == (320, 240)

    async def run() -> None:
        with anyio.fail_after(90):
            await exercise()

    anyio.run(run)
    transport_errors = [
        record.message for record in caplog.records
        if record.name == "mcp.client.stdio" and record.levelno >= logging.ERROR
    ]
    assert not transport_errors, transport_errors
