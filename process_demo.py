#!/usr/bin/env python3
"""A foreground parent/child signal demonstration supplied ready to run."""

from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

PIDS = Path("/run/linux-lab-processes")
EVENTS = Path("/srv/linux-lab/processes/events.log")


def event(message: str) -> None:
    print(message, flush=True)
    with EVENTS.open("a") as stream:
        stream.write(message + "\n")


def child() -> None:
    (PIDS / "child.pid").write_text(f"{os.getpid()}\n")

    def hup(signum: int, frame: object) -> None:
        event("Child received SIGHUP; this demonstration keeps running")

    def term(signum: int, frame: object) -> None:
        event("Child received SIGTERM; exiting with code 0")
        raise SystemExit(0)

    signal.signal(signal.SIGHUP, hup)
    signal.signal(signal.SIGTERM, term)
    event(f"Child PID={os.getpid()} PPID={os.getppid()}")
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        time.sleep(0.1)
    event("Child reached its 300 second limit; exiting with code 0")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["run", "child"])
    args = parser.parse_args()
    if Path(__file__).resolve().parent != Path("/opt/linux-lab"):
        raise SystemExit("Install the supplied course kit in /opt/linux-lab")
    if not PIDS.is_dir() or not EVENTS.parent.is_dir():
        raise SystemExit(
            "First run sudo python3 /opt/linux-lab/lab.py prepare processes-and-signals"
        )
    if args.action == "child":
        child()
        return
    (PIDS / "parent.pid").write_text(f"{os.getpid()}\n")
    process = subprocess.Popen([sys.executable, __file__, "child"])
    event(f"Parent PID={os.getpid()}, child PID={process.pid}")
    result = process.wait(timeout=310)
    if result < 0:
        event(f"Child terminated by signal {signal.Signals(-result).name}")
    else:
        event(f"Child exited with code {result}")


if __name__ == "__main__":
    main()
