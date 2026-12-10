"""Unit and local integration tests for vesta_mcp.locator."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from vesta_mcp.locator import check_vesta, find_vesta


class TestFindVesta(unittest.TestCase):
    def test_explicit_file_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "VESTA.exe"
            exe.write_bytes(b"")
            self.assertEqual(find_vesta(exe), exe.resolve())

    def test_env_var_file_takes_priority(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "VESTA.exe"
            exe.write_bytes(b"")
            with patch.dict(os.environ, {"VESTA_PATH": str(exe)}, clear=False):
                self.assertEqual(find_vesta(), exe.resolve())

    def test_env_var_directory_resolves_executable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "VESTA.exe"
            exe.write_bytes(b"")
            with patch.dict(os.environ, {"VESTA_PATH": tmp}, clear=False):
                self.assertEqual(find_vesta(), exe.resolve())

    def test_invalid_env_var_raises_clear_error(self) -> None:
        with patch.dict(os.environ, {"VESTA_PATH": r"Z:\does\not\exist\VESTA.exe"}, clear=False):
            with self.assertRaises(FileNotFoundError) as ctx:
                find_vesta()
            self.assertIn("VESTA_PATH", str(ctx.exception))

    def test_fallback_to_system_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "VESTA.exe"
            exe.write_bytes(b"")
            with (
                patch.dict(os.environ, {"VESTA_PATH": ""}, clear=False),
                patch("vesta_mcp.locator.DEFAULT_CANDIDATES", ()),
                patch("vesta_mcp.locator.shutil.which", return_value=str(exe)),
            ):
                self.assertEqual(find_vesta(), exe.resolve())

    def test_not_found_raises_clear_error(self) -> None:
        with (
            patch.dict(os.environ, {"VESTA_PATH": ""}, clear=False),
            patch("vesta_mcp.locator.DEFAULT_CANDIDATES", ()),
            patch("vesta_mcp.locator.shutil.which", return_value=None),
        ):
            with self.assertRaises(FileNotFoundError) as ctx:
                find_vesta()
            self.assertIn("VESTA_PATH", str(ctx.exception))


class TestCheckVesta(unittest.TestCase):
    def test_non_positive_timeout_raises(self) -> None:
        with self.assertRaises(ValueError):
            check_vesta(timeout=0)

    def test_timeout_kills_process_and_returns_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "VESTA.exe"
            exe.write_bytes(b"")

            fake_proc = MagicMock()
            fake_proc.__enter__.return_value = fake_proc
            fake_proc.poll.return_value = None
            fake_proc.communicate.side_effect = subprocess.TimeoutExpired(
                cmd=[str(exe)], timeout=1.0
            )
            with patch("vesta_mcp.locator.subprocess.Popen", return_value=fake_proc):
                result = check_vesta(exe, timeout=1.0)

            self.assertFalse(result.ok)
            self.assertIsNone(result.returncode)
            self.assertIn("timed out", result.message)
            fake_proc.kill.assert_called_once()
            fake_proc.wait.assert_called_once()

    def test_missing_output_returns_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "VESTA.exe"
            exe.write_bytes(b"supported by VESTA 3.5.8.\n")

            fake_proc = MagicMock()
            fake_proc.__enter__.return_value = fake_proc
            fake_proc.communicate.return_value = ("", "boom")
            fake_proc.returncode = 1
            with patch("vesta_mcp.locator.subprocess.Popen", return_value=fake_proc):
                result = check_vesta(exe, timeout=5.0)

            self.assertFalse(result.ok)
            self.assertEqual(result.version, "3.5.8")
            self.assertEqual(result.output_bytes, 0)
            self.assertIn("boom", result.message)

    @pytest.mark.live_vesta
    @pytest.mark.usefixtures("requires_vesta")
    def test_real_local_vesta_connectivity(self) -> None:
        result = check_vesta(timeout=15.0)
        self.assertTrue(result.ok, msg=result.message)
        self.assertGreater(result.output_bytes, 0)
        self.assertTrue(result.executable.is_file())


if __name__ == "__main__":
    unittest.main()
