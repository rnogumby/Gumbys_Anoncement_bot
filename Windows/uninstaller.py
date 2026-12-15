#!/usr/bin/env python3

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


APP_NAME = "Gumbys Announcement Bot"
SHORTCUT_NAME = f"{APP_NAME}.lnk"


class UninstallerError(RuntimeError):
    pass


def default_target() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        return base / "Programs" / "GumbysAnnouncementBot"
    return Path.home() / ".local" / "share" / "gumbys-announcement-bot"


def shortcut_path() -> Path:
    app_data = os.environ.get("APPDATA")
    if not app_data:
        raise UninstallerError("APPDATA is unavailable; the Start Menu shortcut cannot be removed.")
    return (
        Path(app_data)
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"
        / SHORTCUT_NAME
    )


def stop_application(target: Path) -> None:
    if os.name != "nt":
        return

    command = (
        "$target = [Environment]::GetEnvironmentVariable('GUMBYS_TARGET'); "
        "$prefix = [IO.Path]::GetFullPath($target).TrimEnd('\\') + '\\'; "
        "Get-CimInstance Win32_Process | "
        "Where-Object { "
        "$_.CommandLine -and "
        "$_.CommandLine.Contains($prefix) -and "
        "$_.CommandLine.Contains('gui.py') "
        "} | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    )
    environment = os.environ.copy()
    environment["GUMBYS_TARGET"] = str(target)
    subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            command,
        ],
        check=True,
        env=environment,
    )


def remove_shortcut() -> None:
    if os.name != "nt":
        return
    shortcut = shortcut_path()
    if shortcut.exists():
        shortcut.unlink()


def validate_target(target: Path) -> None:
    resolved = target.resolve()
    if str(resolved) == resolved.anchor:
        raise UninstallerError("Refusing to remove a filesystem root.")
    if resolved == Path.home().resolve():
        raise UninstallerError("Refusing to remove the current user's home directory.")


def uninstall(args: argparse.Namespace) -> None:
    target = Path(args.target).expanduser().resolve()
    validate_target(target)
    print(f"Installation directory: {target}")

    if args.dry_run:
        print("Dry run complete. No files were changed.")
        return

    stop_application(target)
    if target.exists():
        shutil.rmtree(target)
    remove_shortcut()

    print("")
    print("Uninstallation complete.")
    print(f"Removed application directory: {target}")
    if os.name == "nt":
        print(f"Removed Start Menu shortcut: {shortcut_path()}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Uninstall the Gumbys Announcement Bot."
    )
    parser.add_argument(
        "--target",
        default=str(default_target()),
        help="Installation directory.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show the installation directory without changing files.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        uninstall(args)
    except (
        UninstallerError,
        OSError,
        subprocess.CalledProcessError,
    ) as error:
        print(f"Uninstallation failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
