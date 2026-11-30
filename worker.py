#!/usr/bin/env python3
"""Bounded, disposable processes. Started by lab.py, never edited by learners."""

from __future__ import annotations

import argparse
import os
import resource
import signal
import subprocess
import time
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=["process", "cpu", "deleted-open"])
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_AS, (128 * 1024**2, 128 * 1024**2))
    resource.setrlimit(resource.RLIMIT_CPU, (120, 121))
    if args.kind == "process":
        child = subprocess.Popen(["/usr/bin/sleep", "300"])

        def terminate(signum: int, frame: object) -> None:
            child.terminate()
            child.wait(timeout=5)
            raise SystemExit(128 + signum)

        signal.signal(signal.SIGTERM, terminate)
        signal.signal(signal.SIGHUP, terminate)
        child.wait(timeout=310)
    elif args.kind == "cpu":
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            # One process, bounded wall time and CPU time; no memory growth.
            sum(range(10000))
    else:
        image = Path("/var/lib/linux-lab/disk.img")
        mount = Path("/mnt/linux-lab-data")
        info = subprocess.check_output(
            ["findmnt", "-n", "-o", "SOURCE", "--mountpoint", str(mount)], text=True
        ).strip()
        backing = subprocess.check_output(
            ["losetup", "-n", "-O", "BACK-FILE", info], text=True
        ).strip()
        if Path(backing).resolve() != image.resolve():
            raise SystemExit("Refusing to write outside the lab loop filesystem")
        path = mount / "deleted.bin"
        if path.is_symlink():
            raise SystemExit("Refusing a symbolic link")
        with path.open("wb") as handle:
            for _ in range(16):
                handle.write(b"L" * 1024**2)
            handle.flush()
            os.fsync(handle.fileno())
            path.unlink()
            time.sleep(300)


if __name__ == "__main__":
    main()
