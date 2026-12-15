#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tkinter
import tkinter.filedialog
import urllib.request
import zipfile
from pathlib import Path
from typing import Sequence


SOURCE_ZIP_URL = (
    "https://github.com/rnogumby/Gumbys_Anoncement_bot/"
    "archive/refs/heads/main.zip"
)
WINDOWS_PYTHON_URL = (
    "https://www.python.org/ftp/python/3.14.0/"
    "python-3.14.0-amd64.exe"
)
REQUIRED_SOURCE_FILES = ("bot.py", "gui.py", "requirements.txt", ".env.example")


class InstallerError(RuntimeError):
    pass


def default_target() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        return base / "Programs" / "GumbysAnnouncementBot"
    return Path.home() / ".local" / "share" / "gumbys-announcement-bot"


def prompt_for_target(default: Path) -> Path:
    if os.name == "nt":
        try:
            root = tkinter.Tk()
            try:
                root.withdraw()
                root.attributes("-topmost", True)
                choice = tkinter.filedialog.askdirectory(
                    parent=root,
                    initialdir=str(default),
                    title="Choose installation directory",
                )
            finally:
                root.destroy()
            return (Path(choice).expanduser() if choice else default).resolve()
        except tkinter.TclError as error:
            print(f"Could not open the folder picker ({error}); using the console prompt.")

    print("Choose where to install the application.")
    print(f"Press Enter to use the default: {default}")
    choice = input("Installation directory: ").strip()
    return (Path(choice).expanduser() if choice else default).resolve()


def python_candidates() -> list[list[str]]:
    candidates = []
    if os.name == "nt":
        candidates.extend((["py", "-3.10"], ["py", "-3"], ["python"], ["python3"]))
    else:
        candidates.extend((["python3"], ["python"]))

    executable = Path(sys.executable)
    if executable.name.lower().startswith("python"):
        candidates.insert(0, [str(executable)])

    if os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            candidates.append(
                [str(Path(local_app_data) / "Programs" / "Python" / "Python314" / "python.exe")]
            )
    return candidates


def python_version(command: Sequence[str]) -> tuple[int, int, int] | None:
    try:
        result = subprocess.run(
            [*command, "-c", "import sys; print('.'.join(map(str, sys.version_info[:3])))"],
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None

    try:
        major, minor, patch = (int(part) for part in result.stdout.strip().split("."))
    except (TypeError, ValueError):
        return None
    return major, minor, patch


def find_python() -> list[str]:
    for command in python_candidates():
        version = python_version(command)
        if version and version >= (3, 10, 0):
            return command
    raise InstallerError("Python 3.10 or newer is required.")


def run_privileged(command: Sequence[str]) -> None:
    if os.name == "nt":
        raise InstallerError("System Python installation is only supported on Linux.")

    if hasattr(os, "geteuid") and os.geteuid() == 0:
        subprocess.run(command, check=True)
        return

    sudo = shutil.which("sudo")
    if sudo:
        subprocess.run([sudo, *command], check=True)
        return
    raise InstallerError("Administrator access is required to install Python.")


def install_system_python() -> None:
    if os.name == "nt":
        with tempfile.TemporaryDirectory() as temp_directory:
            installer = Path(temp_directory) / "python-installer.exe"
            print("Downloading Python 3.14...")
            urllib.request.urlretrieve(WINDOWS_PYTHON_URL, installer)
            subprocess.run(
                [
                    str(installer),
                    "/quiet",
                    "InstallAllUsers=0",
                    "PrependPath=1",
                    "Include_pip=1",
                    "Include_test=0",
                ],
                check=True,
            )
        return

    apt_get = shutil.which("apt-get")
    brew = shutil.which("brew")
    dnf = shutil.which("dnf")
    yum = shutil.which("yum")
    pacman = shutil.which("pacman")
    zypper = shutil.which("zypper")

    if brew:
        subprocess.run([brew, "install", "python"], check=True)
    elif apt_get:
        run_privileged([apt_get, "update"])
        run_privileged([apt_get, "install", "-y", "python3", "python3-venv"])
    elif dnf:
        run_privileged([dnf, "install", "-y", "python3", "python3-pip"])
    elif yum:
        run_privileged([yum, "install", "-y", "python3", "python3-pip"])
    elif pacman:
        run_privileged([pacman, "-S", "--noconfirm", "python"])
    elif zypper:
        run_privileged([zypper, "--non-interactive", "install", "python3", "python3-pip"])
    else:
        raise InstallerError(
            "No supported package manager found. Install Python 3.10 or newer manually."
        )


def ensure_python() -> tuple[list[str], bool]:
    try:
        return find_python(), False
    except InstallerError:
        print("Python 3.10 or newer was not found. Installing it...")
        install_system_python()

    try:
        return find_python(), True
    except InstallerError as error:
        raise InstallerError(
            "Python was installed but could not be found. Restart the installer."
        ) from error


def safe_extract(zip_path: Path, destination: Path) -> None:
    destination = destination.resolve()
    with zipfile.ZipFile(zip_path) as archive:
        for member in archive.infolist():
            member_path = (destination / member.filename).resolve()
            if destination != member_path and destination not in member_path.parents:
                raise InstallerError(f"Unsafe archive member: {member.filename}")
        archive.extractall(destination)


def download_source(source_url: str, temp_directory: Path) -> Path:
    zip_path = temp_directory / "source.zip"
    request = urllib.request.Request(source_url, headers={"User-Agent": "GumbysInstaller"})
    print("Downloading the latest application source...")
    with urllib.request.urlopen(request, timeout=60) as response:
        with zip_path.open("wb") as output:
            shutil.copyfileobj(response, output)

    extracted = temp_directory / "source"
    extracted.mkdir()
    safe_extract(zip_path, extracted)

    for candidate in (extracted, *extracted.iterdir()):
        if all((candidate / name).exists() for name in REQUIRED_SOURCE_FILES):
            return candidate
    raise InstallerError("Downloaded source did not contain the application files.")


def source_root(source_url: str) -> tuple[Path, tempfile.TemporaryDirectory[str] | None]:
    if getattr(sys, "frozen", False):
        bundled_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        if all((bundled_root / name).exists() for name in REQUIRED_SOURCE_FILES):
            return bundled_root, None

    local_root = Path(__file__).resolve().parent
    if all((local_root / name).exists() for name in REQUIRED_SOURCE_FILES):
        return local_root, None

    temporary = tempfile.TemporaryDirectory(prefix="gumbys-installer-")
    return download_source(source_url, Path(temporary.name)), temporary


def copy_source(source: Path, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    ignored = shutil.ignore_patterns(
        ".git",
        ".venv",
        "build",
        "dist",
        "__pycache__",
        "*.pyc",
        ".env",
        "notification_state*.json",
        "installer.exe",
    )
    shutil.copytree(source, target, dirs_exist_ok=True, ignore=ignored)


def create_environment(target: Path, python_command: Sequence[str]) -> Path:
    venv_directory = target / ".venv"
    subprocess.run([*python_command, "-m", "venv", str(venv_directory)], check=True)
    venv_python = (
        venv_directory / "Scripts" / "python.exe"
        if os.name == "nt"
        else venv_directory / "bin" / "python"
    )
    if not venv_python.exists():
        raise InstallerError("The virtual environment was created without a Python executable.")
    subprocess.run(
        [str(venv_python), "-m", "pip", "install", "--upgrade", "pip"],
        check=True,
    )
    subprocess.run(
        [str(venv_python), "-m", "pip", "install", "-r", str(target / "requirements.txt")],
        check=True,
    )
    return venv_python


def create_launchers(target: Path) -> tuple[Path, Path]:
    if os.name == "nt":
        launcher = target / "run_gui.cmd"
        launcher.write_text(
            '@echo off\r\n'
            '"%~dp0.venv\\Scripts\\pythonw.exe" "%~dp0gui.py" %*\r\n',
            encoding="utf-8",
        )
    else:
        launcher = target / "run_gui.sh"
        launcher.write_text(
            "#!/bin/sh\n"
            'exec "$(dirname "$0")/.venv/bin/python" '
            '"$(dirname "$0")/gui.py" "$@"\n',
            encoding="utf-8",
        )
        launcher.chmod(0o755)
    return launcher, target / ".env"


def create_env_file(target: Path) -> None:
    env_file = target / ".env"
    if env_file.exists():
        return
    example = target / ".env.example"
    if not example.exists():
        raise InstallerError("The application source does not include .env.example.")
    shutil.copy2(example, env_file)


def create_install_manifest(target: Path, python_installed: bool) -> None:
    local_app_data = os.environ.get(
        "LOCALAPPDATA",
        str(Path.home() / "AppData" / "Local"),
    )
    python_directory = None
    if python_installed:
        python_directory = (
            Path(local_app_data) / "Programs" / "Python" / "Python314"
        )

    manifest = {
        "version": 1,
        "target": str(target),
        "python_installed_by_installer": python_installed,
        "python_directory": str(python_directory) if python_directory else None,
    }
    (target / "install_manifest.json").write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    )


def create_start_menu_shortcut(target: Path, launcher: Path) -> None:
    if os.name != "nt":
        return
    app_data = os.environ.get("APPDATA")
    if not app_data:
        raise InstallerError("APPDATA is unavailable; the Start Menu shortcut was not created.")
    shortcut = (
        Path(app_data)
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"
        / "Gumbys Announcement Bot.lnk"
    )
    shortcut.parent.mkdir(parents=True, exist_ok=True)
    command = (
        "$shell = New-Object -ComObject WScript.Shell; "
        f"$shortcut = $shell.CreateShortcut('{shortcut}'); "
        f"$shortcut.TargetPath = '{launcher}'; "
        f"$shortcut.WorkingDirectory = '{target}'; "
        "$shortcut.Save()"
    )
    subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            command,
        ],
        check=True,
    )


def launch_application(target: Path, venv_python: Path) -> None:
    if os.name == "nt":
        pythonw = venv_python.parent / "pythonw.exe"
        subprocess.Popen([str(pythonw), str(target / "gui.py")], cwd=target)
        return

    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        print("No graphical desktop was detected; skipping automatic launch.")
        return
    subprocess.Popen([str(venv_python), str(target / "gui.py")], cwd=target)


def install(args: argparse.Namespace) -> None:
    target = (
        Path(args.target).expanduser().resolve()
        if args.target
        else prompt_for_target(default_target())
    )
    print(f"Installation directory: {target}")

    if args.dry_run:
        print("Dry run complete. No files or packages were changed.")
        return

    source, temporary = source_root(args.source_url)
    try:
        copy_source(source, target)
        create_env_file(target)
        python_command, python_installed = ensure_python()
        create_install_manifest(target, python_installed)
        venv_python = create_environment(target, python_command)
        launcher, _ = create_launchers(target)
        if not args.no_shortcut:
            create_start_menu_shortcut(target, launcher)
        if not args.no_launch:
            launch_application(target, venv_python)
    finally:
        if temporary is not None:
            temporary.cleanup()

    print("")
    print("Installation complete.")
    print(f"Application: {target}")
    print(f"Configuration: {target / '.env'}")
    print(f"Launcher: {launcher}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Install the Gumbys Announcement Bot."
    )
    parser.add_argument(
        "--target",
        default=None,
        help="Installation directory. If omitted, prompt for one.",
    )
    parser.add_argument(
        "--source-url",
        default=SOURCE_ZIP_URL,
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--no-shortcut",
        action="store_true",
        help="Do not create a Windows Start Menu shortcut.",
    )
    parser.add_argument(
        "--no-launch",
        action="store_true",
        help="Do not launch the dashboard after installation.",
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
        install(args)
    except (
        InstallerError,
        OSError,
        subprocess.CalledProcessError,
        urllib.error.URLError,
        zipfile.BadZipFile,
    ) as error:
        print(f"Installation failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
