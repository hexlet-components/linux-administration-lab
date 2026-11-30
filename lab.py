#!/usr/bin/env python3
"""Prepare and inspect disposable Ubuntu course fixtures without shell wrappers."""

from __future__ import annotations

import argparse
import errno
import grp
import json
import os
import pwd
import shutil
import signal
import stat
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path("/opt/linux-lab")
STATE = Path("/var/lib/linux-lab")
WORK = Path("/srv/linux-lab")
CONFIG = Path("/etc/hexlet-status/app.env")
DATA = Path("/var/lib/hexlet-status/message.txt")
IMAGE = STATE / "disk.img"
MOUNT = Path("/mnt/linux-lab-data")
BACKUP = Path("/var/backups/linux-lab")
UNIT = Path("/etc/systemd/system/hexlet-status.service")
MARKER = "hexlet-linux-administration-lab-v1"
MESSAGE = "Linux lab ready\n"
STORAGE_MESSAGE = "Storage survives remount\n"
DNS_NAME = "status.lab.invalid"
SLUGS = (
    "intro environment filesystem-navigation users-and-groups permissions sudo "
    "packages system-updates processes-and-signals supervisor logging network-basics "
    "dns network-tools ssh ssh-access application-service firewall monitoring "
    "file-system disk-usage persistent-mounts backups restore schedulers troubleshooting"
).split()
CASES = ["configuration", "data-permissions", "bind-address", "missing-data"]
INCIDENTS = {
    "incident-1": "data-permissions",
    "incident-2": "configuration",
    "incident-3": "bind-address",
    "incident-4": "missing-data",
}
SERVICE = """[Unit]
Description=Hexlet status application
After=network.target

[Service]
Type=exec
User=hexlet-status
Group=hexlet-status
WorkingDirectory=/var/lib/hexlet-status
EnvironmentFile=/etc/hexlet-status/app.env
ExecStart=/usr/bin/python3 /opt/linux-lab/app.py
Restart=on-failure
RestartSec=2
UMask=0027

[Install]
WantedBy=multi-user.target
"""


def run(*args: str, required: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        args,
        text=True,
        capture_output=True,
        check=False,
        env={**os.environ, "LC_ALL": "C"},
    )
    if required and result.returncode:
        raise RuntimeError(f"{' '.join(args)}\n{result.stderr or result.stdout}")
    return result


def guard() -> None:
    if sys.platform != "linux" or os.geteuid() != 0:
        raise RuntimeError("Run with sudo inside the disposable Ubuntu VM")
    if Path(__file__).resolve().parent != ROOT:
        raise RuntimeError("Install the supplied directory at /opt/linux-lab first")
    if (ROOT / "COURSE_LAB").read_text().strip() != MARKER:
        raise RuntimeError("The course lab marker does not match")
    release = {}
    for line in Path("/etc/os-release").read_text().splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            release[key] = value.strip('"')
    if release.get("ID") != "ubuntu" or release.get("VERSION_ID") != "24.04":
        raise RuntimeError("This lab supports disposable Ubuntu 24.04 LTS only")
    if Path("/proc/1/comm").read_text().strip() != "systemd":
        raise RuntimeError("PID 1 must be systemd; ordinary containers are unsuitable")


def no_links(path: Path) -> None:
    for candidate in (path, *path.parents):
        if candidate.is_symlink():
            raise RuntimeError(f"Refusing to modify a symlink path: {candidate}")


def directory(
    path: Path, mode: int = 0o755, owner: str = "root", group: str = "root"
) -> None:
    no_links(path)
    path.mkdir(parents=True, exist_ok=True)
    os.chown(path, pwd.getpwnam(owner).pw_uid, grp.getgrnam(group).gr_gid)
    path.chmod(mode)


def write(
    path: Path,
    content: str,
    mode: int = 0o644,
    owner: str = "root",
    group: str = "root",
) -> None:
    no_links(path)
    no_links(path.parent)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    os.chown(path, pwd.getpwnam(owner).pw_uid, grp.getgrnam(group).gr_gid)
    path.chmod(mode)


def remove(path: Path) -> None:
    no_links(path)
    if path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()


def ensure_group(name: str) -> None:
    try:
        grp.getgrnam(name)
    except KeyError:
        run("groupadd", "--system", name)


def ensure_user(name: str, system: bool = False) -> None:
    try:
        pwd.getpwnam(name)
    except KeyError:
        if system:
            run(
                "useradd",
                "--system",
                "--user-group",
                "--home-dir",
                "/var/lib/hexlet-status",
                "--no-create-home",
                "--shell",
                "/usr/sbin/nologin",
                name,
            )
        else:
            run("useradd", "--create-home", "--shell", "/bin/bash", name)
    account = pwd.getpwnam(name)
    if account.pw_uid == 0:
        raise RuntimeError(f"Refusing UID 0 for course account {name}")


def accounts() -> None:
    ensure_user("hexlet-status", system=True)
    ensure_user("labadmin")
    ensure_user("labwriter")
    ensure_user("labviewer")
    ensure_group("labshared")
    run("usermod", "-aG", "sudo", "labadmin")
    run("usermod", "-aG", "labshared", "labadmin")
    run("usermod", "-aG", "labshared", "labwriter")


def ensure_package(package: str) -> None:
    status = run("dpkg-query", "-W", "-f=${Status}", package, required=False)
    if status.returncode == 0 and status.stdout == "install ok installed":
        return
    # Infrastructure preparation only; package management is taught in its lesson.
    print(f"Installing prerequisite package {package}", flush=True)
    subprocess.run(["apt-get", "update"], check=True)
    subprocess.run(["apt-get", "install", "-y", package], check=True)


def systemctl(*args: str, required: bool = True) -> subprocess.CompletedProcess[str]:
    return run("systemctl", *args, required=required)


def stop_app() -> None:
    systemctl("stop", "hexlet-status.service", required=False)


def app_files(bind: str = "127.0.0.1") -> None:
    accounts()
    directory(CONFIG.parent, 0o750, "root", "hexlet-status")
    write(
        CONFIG,
        f"LAB_BIND={bind}\nLAB_PORT=8080\nLAB_DATA={DATA}\n",
        0o640,
        "root",
        "hexlet-status",
    )
    directory(DATA.parent, 0o750, "hexlet-status", "hexlet-status")
    write(DATA, MESSAGE, 0o640, "hexlet-status", "hexlet-status")


def healthy_app(bind: str = "0.0.0.0") -> None:
    stop_app()
    app_files(bind)
    write(UNIT, SERVICE)
    systemctl("daemon-reload")
    systemctl("reset-failed", "hexlet-status.service", required=False)
    systemctl("enable", "--now", "hexlet-status.service")
    for _ in range(30):
        if http_ok():
            return
        time.sleep(0.1)
    raise RuntimeError(
        "Prepared application did not become ready; inspect journalctl -u hexlet-status"
    )


def http_ok() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8080/", timeout=1) as response:
            return response.status == 200 and response.read() == MESSAGE.encode()
    except (OSError, urllib.error.URLError):
        return False


def wildcard_listener() -> bool:
    listeners = run("ss", "-H", "-ltn", "sport = :8080").stdout.splitlines()
    return any(
        len(line.split()) >= 4 and line.split()[3] == "0.0.0.0:8080"
        for line in listeners
    )


def remove_fstab_entry() -> None:
    fstab = Path("/etc/fstab")
    no_links(fstab)
    lines = fstab.read_text().splitlines(keepends=True)
    kept = []
    for line in lines:
        fields = line.split()
        if fields and not fields[0].startswith("#") and len(fields) >= 2:
            if fields[1] == str(MOUNT) and fields[0] != str(IMAGE):
                raise RuntimeError(
                    "Another device uses the course mount point; refusing to continue"
                )
            if fields[0] == str(IMAGE) and fields[1] == str(MOUNT):
                continue
        kept.append(line)
    fstab.write_text("".join(kept))
    systemctl("daemon-reload")


def mounted_source() -> str | None:
    result = run(
        "findmnt", "-n", "-o", "SOURCE", "--mountpoint", str(MOUNT), required=False
    )
    return result.stdout.strip() if result.returncode == 0 else None


def require_lab_mount() -> None:
    source = mounted_source()
    if not source or not source.startswith("/dev/loop"):
        raise RuntimeError(
            "The lab loop filesystem must be mounted at /mnt/linux-lab-data"
        )
    backing = run("losetup", "-n", "-O", "BACK-FILE", source).stdout.strip()
    if Path(backing).resolve() != IMAGE:
        raise RuntimeError("The mount does not belong to the course image")


def image_fixture(formatted: bool) -> None:
    if mounted_source():
        require_lab_mount()
        submounts = run(
            "findmnt", "-R", "-n", "-o", "TARGET", str(MOUNT)
        ).stdout.splitlines()
        if len(submounts) != 1:
            raise RuntimeError(
                "Unmount nested filesystems before preparing this exercise"
            )
        run("umount", str(MOUNT))
    remove_fstab_entry()
    no_links(IMAGE)
    directory(STATE)
    directory(MOUNT)
    if IMAGE.exists() and not IMAGE.is_file():
        raise RuntimeError("The lab disk image must be a regular file")
    with IMAGE.open("wb") as stream:
        stream.truncate(128 * 1024**2)
    IMAGE.chmod(0o600)
    if formatted:
        run("mkfs.ext4", "-q", "-F", str(IMAGE))
        run("mount", "-o", "loop", str(IMAGE), str(MOUNT))
        write(MOUNT / "message.txt", STORAGE_MESSAGE)


def dns_fixture() -> None:
    path = Path("/etc/hosts")
    no_links(path)
    lines = [
        line for line in path.read_text().splitlines() if "# linux-lab-dns" not in line
    ]
    lines.append(f"192.0.2.10 {DNS_NAME} # linux-lab-dns")
    path.write_text("\n".join(lines) + "\n")


def backup_fixture() -> None:
    directory(BACKUP, 0o750)
    remove(WORK / "inputs")
    remove(WORK / "inputs.absent")
    directory(WORK / "inputs")
    write(WORK / "inputs/message.txt", MESSAGE, 0o640)


def make_backup() -> None:
    systemctl("stop", "hexlet-status.service")
    try:
        run(
            "tar",
            "--numeric-owner",
            "-cpf",
            str(BACKUP / "status.new.tar"),
            "-C",
            "/",
            "etc/hexlet-status",
            "var/lib/hexlet-status",
        )
        (BACKUP / "status.new.tar").replace(BACKUP / "status.tar")
    finally:
        systemctl("start", "hexlet-status.service")


def matching_process(pid: int, filename: str) -> bool:
    try:
        args = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
        return str(ROOT / filename).encode() in args
    except OSError:
        return False


def matching_worker(pid: int) -> bool:
    return matching_process(pid, "worker.py")


def signal_demo_pids() -> list[int]:
    return [
        int(path.name)
        for path in Path("/proc").iterdir()
        if path.name.isdigit() and matching_process(int(path.name), "process_demo.py")
    ]


def signal_fixture() -> None:
    for pid in signal_demo_pids():
        os.kill(pid, signal.SIGTERM)
    for _ in range(50):
        if not signal_demo_pids():
            break
        time.sleep(0.1)
    if signal_demo_pids():
        raise RuntimeError("The course signal demonstration has not stopped")
    directory(Path("/run/linux-lab-processes"), owner="ubuntu", group="ubuntu")
    directory(WORK / "processes", owner="ubuntu", group="ubuntu")
    for name in ["parent.pid", "child.pid"]:
        remove(Path("/run/linux-lab-processes") / name)
    write(WORK / "processes/events.log", "", owner="ubuntu", group="ubuntu")
    remove(WORK / "processes/report.txt")


def stop_demos() -> None:
    for name in ["process", "cpu", "deleted-open"]:
        path = STATE / f"{name}.json"
        if not path.exists():
            continue
        pid = int(json.loads(path.read_text())["pid"])
        if matching_worker(pid):
            os.kill(pid, signal.SIGTERM)
            for _ in range(50):
                if not matching_worker(pid):
                    break
                time.sleep(0.1)
            if matching_worker(pid):
                raise RuntimeError(
                    f"Worker {pid} did not stop; inspect before retrying"
                )


def demo(kind: str) -> None:
    if kind == "stop":
        stop_demos()
        print("Course workers stopped")
        return
    if kind in {"deleted-open", "space", "inodes"}:
        require_lab_mount()
    if kind in {"space", "inodes"}:
        directory(MOUNT / "trash")
        try:
            if kind == "space":
                path = MOUNT / "trash/space.bin"
                no_links(path)
                with path.open("wb") as stream:
                    for _ in range(128):
                        stream.write(b"S" * 1024**2)
            else:
                directory(MOUNT / "trash/inodes")
                for number in range(32768):
                    path = MOUNT / "trash/inodes" / f"item-{number}"
                    no_links(path)
                    path.touch(exist_ok=False)
        except OSError as error:
            if error.errno != errno.ENOSPC:
                raise
            print(f"Expected ENOSPC in the bounded lab filesystem ({kind})")
            return
        raise RuntimeError(
            "The bounded limit was reached without ENOSPC; inspect the lab filesystem"
        )
    stop_demos()
    directory(STATE)
    with (STATE / f"{kind}.log").open("ab") as log:
        process = subprocess.Popen(
            ["/usr/bin/python3", str(ROOT / "worker.py"), kind],
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            start_new_session=True,
        )
    write(STATE / f"{kind}.json", json.dumps({"pid": process.pid}) + "\n", 0o600)
    print(f"{kind}: PID {process.pid}; the worker stops automatically")


def announce(slug: str) -> None:
    changes = {
        "intro": "No files are changed.",
        "environment": "No files are changed.",
        "filesystem-navigation": "/etc/hexlet-status/app.env and current.env; /var/lib/hexlet-status/message.txt; /var/log/linux-lab/layout.log; /run/linux-lab-layout/session.txt; /tmp/linux-lab-layout.tmp; /srv/linux-lab/layout (replaced).",
        "users-and-groups": "/var/lib/linux-lab only; target accounts are left for the exercise.",
        "permissions": "Course accounts/groups; /var/lib/hexlet-status/message.txt and parent permissions; /srv/linux-lab/shared (replaced).",
        "sudo": "Course accounts/groups; /etc/sudoers.d/linux-lab (removed).",
        "packages": "/srv/linux-lab/packages is created; no packages are installed.",
        "system-updates": "/srv/linux-lab/system-updates created; unattended-upgrades and needrestart installed only if missing; no upgrade or automatic policy change.",
        "processes-and-signals": "Own process_demo.py processes stopped; /run/linux-lab-processes/{parent.pid,child.pid}, /srv/linux-lab/processes/events.log and report.txt reset.",
        "supervisor": "cron package if missing; cron unmasked, enabled and started; /srv/linux-lab/supervisor created.",
        "logging": "/etc/systemd/system/hexlet-log-demo.service; deliberate failure on port 8081; /srv/linux-lab/logging created.",
        "network-basics": "No network settings are changed.",
        "dns": "Only a line marked # linux-lab-dns in /etc/hosts.",
        "network-tools": "Course accounts; /etc/hexlet-status/app.env, /var/lib/hexlet-status/message.txt; own service stopped.",
        "ssh": "OpenSSH package if missing; labadmin and /home/labadmin/.ssh (keys preserved).",
        "ssh-access": "OpenSSH package if missing; labadmin and /home/labadmin/.ssh (keys preserved).",
        "application-service": "Course service account; own app.env and message.txt removed; own empty directories removed; hexlet-status.service removed and stopped.",
        "file-system": "128 MiB /var/lib/linux-lab/disk.img replaced; own mount and fstab row removed.",
        "disk-usage": "128 MiB disk.img replaced, formatted and mounted; own fstab row removed; bounded filler/trash created inside it.",
        "persistent-mounts": "128 MiB disk.img replaced, formatted and mounted; own fstab row removed.",
    }
    default = "Course accounts, app.env, message.txt, hexlet-status.service replaced; own service enabled and started."
    print(
        f"Preparing {slug}.\nObjects changed: {changes.get(slug, default)}", flush=True
    )
    if slug in {"backups", "restore", "schedulers", "troubleshooting"}:
        print(
            "Also: /srv/linux-lab/inputs, /var/backups/linux-lab/status.tar (restore/troubleshooting only), own backup units (schedulers only).",
            flush=True,
        )


def prepare(slug: str) -> None:
    announce(slug)
    if slug in {"intro", "environment", "network-basics"}:
        return
    directory(STATE)
    directory(WORK)
    if slug == "filesystem-navigation":
        directory(CONFIG.parent)
        directory(DATA.parent)
        write(CONFIG, f"LAB_BIND=127.0.0.1\nLAB_PORT=8080\nLAB_DATA={DATA}\n")
        write(DATA, MESSAGE)
        write(Path("/var/log/linux-lab/layout.log"), "application prepared\n")
        write(Path("/run/linux-lab-layout/session.txt"), "temporary session state\n")
        write(Path("/tmp/linux-lab-layout.tmp"), "disposable scratch data\n")
        link = CONFIG.parent / "current.env"
        if link.is_symlink():
            link.unlink()
        elif link.exists():
            raise RuntimeError("current.env already exists as a regular file")
        link.symlink_to("app.env")
        remove(WORK / "layout")
        directory(WORK / "layout", owner="ubuntu", group="ubuntu")
        directory(WORK / "layout/incoming", owner="ubuntu", group="ubuntu")
        for name in ["etc", "var-lib", "var-log", "run", "tmp", "srv"]:
            directory(
                WORK / "layout/destination" / name, owner="ubuntu", group="ubuntu"
            )
        os.chown(
            WORK / "layout/destination",
            pwd.getpwnam("ubuntu").pw_uid,
            grp.getgrnam("ubuntu").gr_gid,
        )
        contents = {
            "app.env": CONFIG.read_text(),
            "message.txt": MESSAGE,
            "layout.log": "application prepared\n",
            "session.txt": "temporary session state\n",
            "scratch.tmp": "disposable scratch data\n",
            "index.html": "<h1>Linux lab</h1>\n",
        }
        for name, text in contents.items():
            write(WORK / "layout/incoming" / name, text, owner="ubuntu", group="ubuntu")
        write(
            WORK / "layout/description.txt",
            "app.env config; message.txt persistent application data; layout.log event log; session.txt runtime state; scratch.tmp disposable data; index.html served content.\n",
            owner="ubuntu",
            group="ubuntu",
        )
    elif slug == "users-and-groups":
        return
    elif slug == "permissions":
        accounts()
        directory(DATA.parent, 0o700)
        write(DATA, MESSAGE, 0o640, "root", "hexlet-status")
        remove(WORK / "shared")
        directory(WORK / "shared")
    elif slug == "sudo":
        ensure_user("laboperator")
        remove(Path("/etc/sudoers.d/linux-lab"))
    elif slug == "packages":
        directory(WORK / "packages", owner="ubuntu", group="ubuntu")
    elif slug == "system-updates":
        ensure_package("unattended-upgrades")
        ensure_package("needrestart")
        directory(WORK / "system-updates", owner="ubuntu", group="ubuntu")
    elif slug == "processes-and-signals":
        signal_fixture()
    elif slug == "supervisor":
        ensure_package("cron")
        directory(WORK / "supervisor", owner="ubuntu", group="ubuntu")
        systemctl("unmask", "cron.service")
        systemctl("enable", "--now", "cron.service")
    elif slug == "logging":
        directory(WORK / "logging", owner="ubuntu", group="ubuntu")
        unit = Path("/etc/systemd/system/hexlet-log-demo.service")
        write(
            unit,
            "[Unit]\nDescription=Course logging failure\n[Service]\nType=exec\nEnvironment=LAB_PORT=8081\nEnvironment=LAB_DATA=/srv/linux-lab/missing.txt\nExecStart=/usr/bin/python3 /opt/linux-lab/app.py\n",
        )
        remove(WORK / "missing.txt")
        systemctl("daemon-reload")
        systemctl("disable", "hexlet-log-demo.service", required=False)
        systemctl("restart", "hexlet-log-demo.service", required=False)
        time.sleep(0.3)
    elif slug == "dns":
        dns_fixture()
    elif slug in {"ssh", "ssh-access"}:
        ensure_package("openssh-server")
        accounts()
        directory(Path("/home/labadmin/.ssh"), 0o700, "labadmin", "labadmin")
        systemctl("start", "ssh.service")
    elif slug in {"network-tools", "application-service"}:
        stop_app()
        if slug == "application-service":
            ensure_user("hexlet-status", system=True)
            systemctl("disable", "hexlet-status.service", required=False)
            remove(UNIT)
            remove(CONFIG)
            remove(DATA)
            link = CONFIG.parent / "current.env"
            if link.is_symlink() and os.readlink(link) == "app.env":
                link.unlink()
            for folder in [CONFIG.parent, DATA.parent]:
                if folder.exists() and not any(folder.iterdir()):
                    folder.rmdir()
            systemctl("daemon-reload")
        else:
            app_files()
    elif slug in {"file-system", "disk-usage", "persistent-mounts"}:
        stop_demos()
        image_fixture(slug != "file-system")
        if slug == "disk-usage":
            with (MOUNT / "filler.bin").open("wb") as stream:
                for _ in range(48):
                    stream.write(b"F" * 1024**2)
            directory(MOUNT / "trash")
            for number in range(256):
                write(MOUNT / "trash" / f"item-{number}", "x\n")
    else:
        healthy_app()
        if slug == "firewall":
            ensure_package("ufw")
        if slug in {"backups", "restore", "schedulers", "troubleshooting"}:
            backup_fixture()
        if slug in {"restore", "troubleshooting"}:
            make_backup()
        if slug == "restore":
            systemctl("stop", "hexlet-status.service")
            remove(DATA)
            directory(WORK / "restore")
        if slug == "schedulers":
            systemctl("disable", "--now", "hexlet-backup.timer", required=False)
            systemctl("stop", "hexlet-backup.service", required=False)
            remove(Path("/etc/systemd/system/hexlet-backup.service"))
            remove(Path("/etc/systemd/system/hexlet-backup.timer"))
            remove(BACKUP / "inputs.tar")
            remove(BACKUP / "inputs.new.tar")
            systemctl("daemon-reload")
    print("Prepared. Read the lesson task before changing this state.")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)
    print(f"PASS {message}")


def property_value(name: str, prop: str) -> str:
    return systemctl("show", name, f"--property={prop}", "--value").stdout.strip()


def app_check() -> None:
    require(
        systemctl("is-active", "hexlet-status.service", required=False).returncode == 0,
        "Application service is active",
    )
    require(
        systemctl("is-enabled", "hexlet-status.service", required=False).returncode
        == 0,
        "Application service is enabled",
    )
    require(
        property_value("hexlet-status.service", "User") == "hexlet-status",
        "Service uses its own account",
    )
    require(
        property_value("hexlet-status.service", "Group") == "hexlet-status",
        "Service uses its own group",
    )
    require(
        property_value("hexlet-status.service", "UMask") == "0027",
        "Service UMask is 0027",
    )
    require(
        str(CONFIG) in property_value("hexlet-status.service", "EnvironmentFiles"),
        "Service loads its configuration file",
    )
    for path, owner in [(CONFIG, "root"), (DATA, "hexlet-status")]:
        metadata = path.stat()
        require(
            (
                metadata.st_uid,
                metadata.st_gid,
                stat.S_IMODE(metadata.st_mode),
            )
            == (
                pwd.getpwnam(owner).pw_uid,
                grp.getgrnam("hexlet-status").gr_gid,
                0o640,
            ),
            f"{path} has its intended owner/group/mode",
        )
    require(
        wildcard_listener(),
        "The application listens on all guest IPv4 interfaces",
    )
    require(http_ok(), "HTTP response contains the expected application data")


def tar_check() -> None:
    archive = BACKUP / "status.tar"
    require(archive.is_file(), "status.tar exists")
    with tarfile.open(archive) as stream:
        for path in [CONFIG, DATA]:
            member = stream.getmember(str(path).lstrip("/"))
            expected = path.stat()
            require(member.isfile(), f"Archive contains regular file {path}")
            require(
                (member.uid, member.gid, member.mode)
                == (expected.st_uid, expected.st_gid, stat.S_IMODE(expected.st_mode)),
                f"Archive preserves UID/GID/mode for {path}",
            )
            handle = stream.extractfile(member)
            require(
                handle is not None and handle.read() == path.read_bytes(),
                f"Archive preserves contents of {path}",
            )


def check(slug: str) -> None:
    if slug in {"intro", "environment"}:
        require(
            Path("/proc/1/comm").read_text().strip() == "systemd", "PID 1 is systemd"
        )
    elif slug == "filesystem-navigation":
        pairs = {
            "etc": "app.env",
            "var-lib": "message.txt",
            "var-log": "layout.log",
            "run": "session.txt",
            "tmp": "scratch.tmp",
            "srv": "index.html",
        }
        for folder, name in pairs.items():
            require(
                (WORK / "layout/destination" / folder / name).read_bytes()
                == (WORK / "layout/incoming" / name).read_bytes(),
                f"{name} was copied to its intended role",
            )
        link = WORK / "layout/destination/etc/current.env"
        require(
            link.is_symlink() and os.readlink(link) == "app.env",
            "The learner configuration symlink has relative target app.env",
        )
        require(
            link.resolve() == WORK / "layout/destination/etc/app.env",
            "The symlink resolves to the copied configuration",
        )
    elif slug == "users-and-groups":
        admin = pwd.getpwnam("labadmin")
        service = pwd.getpwnam("hexlet-status")
        require(
            admin.pw_dir == "/home/labadmin" and Path(admin.pw_dir).is_dir(),
            "Administrative account has its home",
        )
        require(
            admin.pw_shell == "/bin/bash",
            "Administrative account has an interactive shell",
        )
        require(
            "labadmin" in grp.getgrnam("sudo").gr_mem,
            "Administrative account belongs to sudo",
        )
        require(
            "labadmin" in grp.getgrnam("labshared").gr_mem,
            "Administrative account belongs to labshared",
        )
        require(
            admin.pw_gid == grp.getgrnam("labadmin").gr_gid,
            "Administrative account has its own main group",
        )
        require(
            run("passwd", "-S", "labadmin").stdout.split()[1] == "P",
            "The administrative account has a local sudo password",
        )
        require(
            service.pw_shell == "/usr/sbin/nologin",
            "Service account has no interactive shell",
        )
        require(
            service.pw_dir == str(DATA.parent),
            "The service account home points to its data directory",
        )
        require(
            run("passwd", "-S", "hexlet-status").stdout.split()[1] == "L",
            "The service account password is locked",
        )
        require(
            all(
                "hexlet-status" not in grp.getgrnam(name).gr_mem
                for name in ["sudo", "labshared"]
            ),
            "The service has no administrative or shared-group membership",
        )
    elif slug == "permissions":
        folder = WORK / "shared"
        metadata = folder.stat()
        require(
            metadata.st_uid == 0
            and metadata.st_gid == grp.getgrnam("labshared").gr_gid,
            "Shared directory belongs to root:labshared",
        )
        require(
            stat.S_IMODE(metadata.st_mode) == 0o2770, "Shared directory mode is 2770"
        )
        require(
            run(
                "runuser",
                "-u",
                "labwriter",
                "--",
                "test",
                "-w",
                str(folder),
                required=False,
            ).returncode
            == 0,
            "labwriter can create files in the shared directory",
        )
        require(
            run(
                "runuser",
                "-u",
                "labviewer",
                "--",
                "test",
                "-x",
                str(folder),
                required=False,
            ).returncode
            != 0,
            "labviewer cannot traverse the shared directory",
        )
        for name, mode in [("note.txt", 0o660), ("drafts", 0o2770)]:
            info = (folder / name).stat()
            require(
                info.st_gid == grp.getgrnam("labshared").gr_gid
                and stat.S_IMODE(info.st_mode) == mode,
                f"{name} inherited labshared and the intended mode",
            )
        require(
            run(
                "runuser",
                "-u",
                "hexlet-status",
                "--",
                "test",
                "-r",
                str(DATA),
                required=False,
            ).returncode
            == 0,
            "The service can read its data through every parent directory",
        )
        require(
            run(
                "runuser",
                "-u",
                "hexlet-status",
                "--",
                "test",
                "-w",
                str(DATA.parent),
                required=False,
            ).returncode
            != 0,
            "The service cannot create files in the data directory",
        )
        require(
            run(
                "runuser",
                "-u",
                "labviewer",
                "--",
                "test",
                "-r",
                str(DATA),
                required=False,
            ).returncode
            != 0,
            "The unrelated viewer cannot read service data",
        )
    elif slug == "sudo":
        require(
            run("visudo", "-c", required=False).returncode == 0,
            "sudoers configuration is valid",
        )
        policy = Path("/etc/sudoers.d/linux-lab")
        require(
            not policy.exists()
            or not any(
                line.strip() and not line.lstrip().startswith("#")
                for line in policy.read_text().splitlines()
            ),
            "The temporary course policy has been revoked",
        )
        require(
            run(
                "runuser",
                "-u",
                "laboperator",
                "--",
                "sudo",
                "-n",
                "/usr/bin/id",
                "-u",
                "root",
                required=False,
            ).returncode
            != 0,
            "The revoked id command is denied",
        )
        require(
            run(
                "runuser",
                "-u",
                "laboperator",
                "--",
                "sudo",
                "-n",
                "/usr/bin/id",
                "-un",
                "root",
                required=False,
            ).returncode
            != 0,
            "The other id invocation is denied",
        )
        require(
            "laboperator" not in grp.getgrnam("sudo").gr_mem,
            "laboperator has no sudo group membership",
        )
        require(
            run("sudo", "-l", "-U", "ubuntu", required=False).returncode == 0,
            "The management account retains its sudo policy",
        )
        print(
            "MANUAL Before revocation, verify the exact allowed command and a denied alternative in a second session."
        )
    elif slug == "packages":
        require(
            run("dpkg-query", "-W", "-f=${Status}", "cron", required=False).stdout
            == "install ok installed",
            "cron is installed",
        )
        require(
            "cron:" in run("dpkg-query", "-S", "/usr/sbin/cron").stdout,
            "dpkg identifies the owner of the cron executable",
        )
        require(
            run("dpkg-query", "-W", "-f=${Status}", "lsof", required=False).stdout
            == "install ok installed",
            "lsof is installed",
        )
        require(
            run("dpkg-query", "-W", "-f=${Status}", "joe", required=False).stdout
            != "install ok installed"
            and not Path("/etc/joe/joerc").exists(),
            "The disposable joe package and its configuration were purged",
        )
        require(
            bool((WORK / "packages/report.txt").read_text().strip()),
            "The package investigation report exists",
        )
    elif slug == "system-updates":
        require(
            shutil.which("apt") is not None and shutil.which("dpkg") is not None,
            "Package-management tools are available",
        )
        audit = run("dpkg", "--audit", required=False)
        require(
            audit.returncode == 0 and not audit.stdout.strip(),
            "dpkg reports no incomplete package operation",
        )
        require(
            run(
                "dpkg-query",
                "-W",
                "-f=${Status}",
                "unattended-upgrades",
                required=False,
            ).stdout
            == "install ok installed",
            "The automatic-maintenance package is installed",
        )
        require(
            bool((WORK / "system-updates/report.txt").read_text().strip()),
            "The update investigation report exists",
        )
        print(f"Reboot marker present: {Path('/var/run/reboot-required').exists()}")
        print("MANUAL Review the planned changes, maintenance log and update result.")
    elif slug == "processes-and-signals":
        require(not signal_demo_pids(), "The course parent and child have terminated")
        require(
            bool((WORK / "processes/report.txt").read_text().strip()),
            "The signal investigation report exists",
        )
    elif slug == "supervisor":
        require(
            systemctl("is-active", "cron.service", required=False).returncode == 0,
            "cron is active",
        )
        require(
            systemctl("is-enabled", "cron.service", required=False).returncode == 0,
            "cron is enabled for boot",
        )
        require(
            bool((WORK / "supervisor/report.txt").read_text().strip()),
            "The service lifecycle report exists",
        )
        print("MANUAL Reboot the VM and check again.")
    elif slug == "logging":
        require(
            property_value("hexlet-log-demo.service", "ActiveState") == "failed",
            "The prepared service failed",
        )
        journal = run(
            "journalctl", "-u", "hexlet-log-demo.service", "-b", "--no-pager"
        ).stdout
        require(
            "/srv/linux-lab/missing.txt" in journal,
            "The current-boot journal identifies the missing data path",
        )
        require(
            "Startup failed" in journal, "The application recorded its startup failure"
        )
        require(
            bool((WORK / "logging/report.txt").read_text().strip()),
            "The journal investigation report exists",
        )
    elif slug == "network-basics":
        require(
            run("ip", "-j", "address", "show", "lo").stdout.strip() != "[]",
            "Loopback exists",
        )
        interfaces = json.loads(run("ip", "-j", "-4", "address").stdout)
        require(
            any(
                item["ifname"] != "lo" and item.get("addr_info") for item in interfaces
            ),
            "A non-loopback IPv4 address exists",
        )
        require(
            bool(json.loads(run("ip", "-j", "route", "show", "default").stdout)),
            "A default route exists",
        )
    elif slug == "dns":
        answers = run("getent", "ahostsv4", DNS_NAME).stdout.splitlines()
        require(
            bool(answers) and all(line.split()[0] == "127.0.0.1" for line in answers),
            "The system resolver returns 127.0.0.1 for the lab name",
        )
    elif slug == "network-tools":
        require(
            wildcard_listener(),
            "The foreground application listens on all guest IPv4 interfaces",
        )
        require(http_ok(), "The foreground HTTP process serves the expected data")
        with urllib.request.urlopen(
            "http://127.0.0.1:8080/health", timeout=1
        ) as response:
            require(response.read() == b"ok\n", "The health endpoint replies with ok")
        print("MANUAL Compare guest and host access and the listening bind address.")
    elif slug in {"ssh", "ssh-access"}:
        require(
            run("/usr/sbin/sshd", "-t", required=False).returncode == 0,
            "sshd configuration is valid",
        )
        folder = Path("/home/labadmin/.ssh")
        require(stat.S_IMODE(folder.stat().st_mode) == 0o700, ".ssh has mode 700")
        require(
            folder.stat().st_uid == pwd.getpwnam("labadmin").pw_uid,
            ".ssh belongs to labadmin",
        )
        keys = folder / "authorized_keys"
        if slug == "ssh":
            require(
                keys.is_file() and bool(keys.read_text().strip()),
                "The learner public key has been installed",
            )
            require(
                "ssh-ed25519" in keys.read_text(), "An Ed25519 public key is installed"
            )
            require(
                run("ssh-keygen", "-l", "-f", str(keys), required=False).returncode
                == 0,
                "The installed public key can be parsed",
            )
            note = Path("/home/labadmin/ssh-note.txt")
            require(
                bool(note.read_text().strip())
                and note.stat().st_uid == pwd.getpwnam("labadmin").pw_uid,
                "The learner-owned SSH transfer note exists",
            )
        if slug == "ssh-access":
            supplied = Path("/home/ubuntu/linux-admin_ed25519.pub")
            fingerprint = run("ssh-keygen", "-l", "-f", str(supplied)).stdout.split()[1]
            current = run("ssh-keygen", "-l", "-f", str(keys), required=False).stdout
            require(
                fingerprint not in current,
                "The dedicated learner key was revoked while other keys are retained",
            )
            effective = run(
                "/usr/sbin/sshd",
                "-T",
                "-C",
                "user=labadmin,addr=127.0.0.1,host=localhost",
            ).stdout.splitlines()
            require(
                "maxauthtries 3" in effective,
                "The per-user effective SSH setting is applied",
            )
        if keys.exists():
            require(
                stat.S_IMODE(keys.stat().st_mode) == 0o600,
                "authorized_keys has mode 600",
            )
            require(
                keys.stat().st_uid == pwd.getpwnam("labadmin").pw_uid,
                "authorized_keys belongs to labadmin",
            )
        print(
            "MANUAL Test a new host-to-VM SSH session; for ssh-access also test the revoked key."
        )
    elif slug in {"application-service", "troubleshooting"}:
        app_check()
    elif slug == "firewall":
        app_check()
        status = run("ufw", "status").stdout
        require("Status: active" in status, "UFW is active")
        require(
            all(
                any(
                    line.startswith(port) and "ALLOW" in line.split()
                    for line in status.splitlines()
                )
                for port in ["22/tcp", "8080/tcp"]
            ),
            "UFW lists allow rules for the course SSH and HTTP ports",
        )
        print(
            "MANUAL Verify allowed and denied NEW connections from the host; listing rules alone is insufficient."
        )
    elif slug == "monitoring":
        app_check()
        path = STATE / "cpu.json"
        if path.exists():
            require(
                not matching_worker(int(json.loads(path.read_text())["pid"])),
                "The bounded CPU worker has stopped",
            )
        print("MANUAL Compare MemAvailable, process CPU and the illustrative OOM log.")
    elif slug in {"file-system", "persistent-mounts", "disk-usage"}:
        require_lab_mount()
        require(
            run(
                "findmnt", "-n", "-o", "FSTYPE", "--mountpoint", str(MOUNT)
            ).stdout.strip()
            == "ext4",
            "The mounted lab filesystem is ext4",
        )
        require(
            (MOUNT / "message.txt").read_text() == STORAGE_MESSAGE,
            "The lab data survives remounting",
        )
        if slug == "persistent-mounts":
            require(
                run("findmnt", "--verify", required=False).returncode == 0,
                "fstab passes findmnt --verify",
            )
            rows = [
                line.split()
                for line in Path("/etc/fstab").read_text().splitlines()
                if line.strip() and not line.lstrip().startswith("#")
            ]
            matching = [
                row
                for row in rows
                if len(row) >= 4 and row[0] == str(IMAGE) and row[1] == str(MOUNT)
            ]
            require(len(matching) == 1, "fstab has one course image entry")
            require(
                {"loop", "nofail"}.issubset(set(matching[0][3].split(","))),
                "The image entry specifies loop and nofail",
            )
            print(
                "MANUAL Check missing-image behavior and a real VM reboot after the proved snapshot rollback."
            )
        if slug == "disk-usage":
            require(
                not any(
                    (MOUNT / name).exists()
                    for name in ["filler.bin", "trash", "deleted.bin"]
                ),
                "The disposable filler data has been removed",
            )
            info = os.statvfs(MOUNT)
            require(
                info.f_bavail > info.f_blocks // 2,
                "More than half the filesystem blocks are available",
            )
            path = STATE / "deleted-open.json"
            if path.exists():
                require(
                    not matching_worker(int(json.loads(path.read_text())["pid"])),
                    "The deleted-file holder has closed its descriptor",
                )
    elif slug == "backups":
        tar_check()
        print(
            "MANUAL Preserve a copy outside the VM and check exclusions and retention requirements."
        )
    elif slug == "restore":
        require(DATA.read_text() == MESSAGE, "The application data has been restored")
        metadata = DATA.stat()
        account = pwd.getpwnam("hexlet-status")
        require(
            (metadata.st_uid, metadata.st_gid, stat.S_IMODE(metadata.st_mode))
            == (account.pw_uid, grp.getgrnam("hexlet-status").gr_gid, 0o640),
            "The data owner/group/mode have been restored",
        )
        app_check()
        print(
            "MANUAL Also inspect the separate staging restore before replacing live data."
        )
    elif slug == "schedulers":
        service = Path("/etc/systemd/system/hexlet-backup.service")
        timer = Path("/etc/systemd/system/hexlet-backup.timer")
        require(
            run(
                "systemd-analyze", "verify", str(service), str(timer), required=False
            ).returncode
            == 0,
            "Backup units pass systemd validation",
        )
        require(
            property_value("hexlet-backup.service", "Type") == "oneshot",
            "Backup service is oneshot",
        )
        require(
            systemctl("is-active", "hexlet-backup.timer", required=False).returncode
            == 0,
            "Backup timer is active",
        )
        require(
            systemctl("is-enabled", "hexlet-backup.timer", required=False).returncode
            == 0,
            "Backup timer is enabled",
        )
        require(
            property_value("hexlet-backup.timer", "Persistent") == "yes",
            "The calendar timer is persistent",
        )
        with tarfile.open(BACKUP / "inputs.tar") as archive:
            handle = archive.extractfile("inputs/message.txt")
            require(
                handle is not None and handle.read() == MESSAGE.encode(),
                "The scheduled operation actually copied the immutable input",
            )
        print(
            "MANUAL Induce a tar failure, verify the old archive remains unchanged, and restore the input."
        )
    print(f"CHECK COMPLETE {slug}")


def break_case(case: str) -> None:
    print(
        f"Preparing independent failure {case}; app config/data/unit and status.tar will be replaced.",
        flush=True,
    )
    case = INCIDENTS.get(case, case)
    healthy_app()
    backup_fixture()
    make_backup()
    stop_app()
    if case == "configuration":
        write(
            CONFIG,
            f"LAB_BIND=0.0.0.0\nLAB_PORT=invalid\nLAB_DATA={DATA}\n",
            0o640,
            "root",
            "hexlet-status",
        )
    elif case == "data-permissions":
        DATA.chmod(0o000)
    elif case == "bind-address":
        write(
            CONFIG,
            f"LAB_BIND=127.0.0.1\nLAB_PORT=8080\nLAB_DATA={DATA}\n",
            0o640,
            "root",
            "hexlet-status",
        )
    else:
        remove(DATA)
    systemctl("start", "hexlet-status.service", required=False)
    print(
        "One course failure is now prepared. Diagnose it before changing anything else."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ["prepare", "check"]:
        sub.add_parser(action).add_argument("slug", choices=SLUGS)
    for action in ["break", "reset"]:
        sub.add_parser(action).add_argument("case", choices=CASES + list(INCIDENTS))
    sub.add_parser("demo").add_argument(
        "kind", choices=["cpu", "deleted-open", "space", "inodes", "stop"]
    )
    args = parser.parse_args()
    guard()
    if args.action == "prepare":
        prepare(args.slug)
    elif args.action == "check":
        check(args.slug)
    elif args.action == "break":
        break_case(args.case)
    elif args.action == "reset":
        print(f"Resetting {args.case}: replacing own app config/data/unit.", flush=True)
        healthy_app()
    else:
        demo(args.kind)


if __name__ == "__main__":
    try:
        main()
    except (
        OSError,
        RuntimeError,
        ValueError,
        KeyError,
        tarfile.TarError,
        subprocess.CalledProcessError,
    ) as error:
        print(f"FAIL {error}", file=sys.stderr)
        sys.exit(1)
