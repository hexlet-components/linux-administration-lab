"""Smoke-тесты комплекта, которые не меняют систему.

prepare и check меняют учебную VM и требуют root внутри /opt/linux-lab, поэтому
здесь проверяется только то, что безопасно на любой машине: справка, отказ
защиты до изменений и работа HTTP-приложения.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ["app.py", "lab.py", "process_demo.py", "worker.py"]


def run(
    *args: str, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class LabTest(unittest.TestCase):
    def test_scripts_compile(self) -> None:
        for name in SCRIPTS:
            with self.subTest(name=name):
                result = run("-m", "py_compile", name)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_help_lists_actions_and_slugs(self) -> None:
        result = run("lab.py", "--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        for action in ["prepare", "check", "break", "reset", "demo"]:
            self.assertIn(action, result.stdout)
        slugs = run("lab.py", "prepare", "--help")
        self.assertEqual(slugs.returncode, 0, slugs.stderr)
        self.assertIn("environment", slugs.stdout)
        self.assertIn("troubleshooting", slugs.stdout)

    def test_guard_refuses_outside_lab_vm(self) -> None:
        result = run("lab.py", "prepare", "environment")
        self.assertNotEqual(result.returncode, 0)
        self.assertRegex(
            result.stderr, r"sudo inside the disposable Ubuntu VM|/opt/linux-lab"
        )

    def test_marker_matches_lab(self) -> None:
        marker = (ROOT / "COURSE_LAB").read_text().strip()
        self.assertIn(f'"{marker}"', (ROOT / "lab.py").read_text())


class AppTest(unittest.TestCase):
    def start(self, data: Path) -> tuple[subprocess.Popen[bytes], int]:
        port = free_port()
        env = {**os.environ, "LAB_DATA": str(data), "LAB_PORT": str(port)}
        proc = subprocess.Popen(
            [sys.executable, "app.py"],
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.addCleanup(proc.wait, 5)
        self.addCleanup(proc.terminate)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                    return proc, port
            except OSError:
                time.sleep(0.1)
        self.fail("app.py did not start listening")

    def get(self, port: int, path: str) -> tuple[int, str]:
        try:
            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}{path}", timeout=5
            ) as response:
                return response.status, response.read().decode()
        except urllib.error.HTTPError as error:
            return error.code, ""

    def test_serves_data_health_and_404(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "message.txt"
            data.write_text("Hello from lab\n")
            _, port = self.start(data)
            self.assertEqual(self.get(port, "/"), (200, "Hello from lab\n"))
            self.assertEqual(self.get(port, "/health"), (200, "ok\n"))
            self.assertEqual(self.get(port, "/missing")[0], 404)

    def test_missing_data_fails_startup(self) -> None:
        env = {
            **os.environ,
            "LAB_DATA": "/nonexistent/message.txt",
            "LAB_PORT": str(free_port()),
        }
        result = run("app.py", env=env)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Startup failed", result.stderr)


if __name__ == "__main__":
    unittest.main()
