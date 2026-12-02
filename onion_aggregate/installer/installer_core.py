"""Core install, update, and uninstall logic for OnionAggregate."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

from onion_aggregate.core.config import (
    APP_DISPLAY_NAME,
    APP_NAME,
    APP_PUBLISHER,
    APP_VERSION,
    get_bundled_resource_dir,
    get_tor_runtime_dir,
)

MAIN_EXE_NAME = "OnionAggregate.exe" if sys.platform == "win32" else "OnionAggregate"
SETUP_EXE_NAME = "OnionAggregate-Setup.exe" if sys.platform == "win32" else "OnionAggregate-Setup"
UNINSTALL_REG_PATH = rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{APP_NAME}"


@dataclass(slots=True)
class InstalledInfo:
    version: str
    install_dir: Path
    installed_at: str


def get_default_install_dir() -> Path:
    if sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(local_app_data) / APP_NAME
    if sys.platform == "darwin":
        return Path.home() / "Applications" / APP_NAME
    xdg_data = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(xdg_data) / APP_NAME


def get_payload_executable() -> Path:
    """Locate the bundled Main App executable inside PyInstaller _MEIPASS or dist/."""
    candidates = [
        get_bundled_resource_dir() / "payload" / MAIN_EXE_NAME,
        Path(__file__).resolve().parent.parent.parent / "dist" / MAIN_EXE_NAME,
    ]
    for p in candidates:
        if p.is_file():
            return p
    raise FileNotFoundError(
        f"Bundled main application payload '{MAIN_EXE_NAME}' not found. "
        "Build the main app first before building/running the installer."
    )


def get_installed_info(install_dir: Optional[Path] = None) -> Optional[InstalledInfo]:
    target = install_dir or get_default_install_dir()
    meta_file = target / "version.json"
    exe_file = target / MAIN_EXE_NAME
    if not exe_file.is_file():
        return None
    if meta_file.is_file():
        try:
            data = json.loads(meta_file.read_text(encoding="utf-8"))
            return InstalledInfo(
                version=str(data.get("version", "0.0.0")),
                install_dir=target,
                installed_at=str(data.get("installed_at", "")),
            )
        except Exception:
            pass
    return InstalledInfo(version="unknown", install_dir=target, installed_at="")


def stop_running_main_app() -> None:
    """Terminate any running OnionAggregate main process before update/uninstall."""
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/F", "/IM", MAIN_EXE_NAME],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    else:
        subprocess.run(
            ["pkill", "-f", MAIN_EXE_NAME],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    time.sleep(0.5)


def _create_windows_shortcut(link_path: Path, target_path: Path, args: str = "", desc: str = "") -> None:
    link_path.parent.mkdir(parents=True, exist_ok=True)
    ps_script = (
        "$ws = New-Object -ComObject WScript.Shell; "
        f"$s = $ws.CreateShortcut('{str(link_path).replace(chr(39), chr(39)*2)}'); "
        f"$s.TargetPath = '{str(target_path).replace(chr(39), chr(39)*2)}'; "
        f"$s.WorkingDirectory = '{str(target_path.parent).replace(chr(39), chr(39)*2)}'; "
        f"$s.Arguments = '{args.replace(chr(39), chr(39)*2)}'; "
        f"$s.Description = '{desc.replace(chr(39), chr(39)*2)}'; "
        "$s.Save()"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )


def _windows_start_menu_dir() -> Path:
    app_data = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    return Path(app_data) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / APP_NAME


def _windows_desktop_dir() -> Path:
    return Path(os.environ.get("USERPROFILE") or str(Path.home())) / "Desktop"


def _register_windows_uninstaller(install_dir: Path, setup_exe: Path) -> None:
    if sys.platform != "win32":
        return
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_REG_PATH) as key:
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_DISPLAY_NAME)
        winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
        winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, APP_PUBLISHER)
        winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, str(install_dir))
        winreg.SetValueEx(key, "UninstallString", 0, winreg.REG_SZ, f'"{setup_exe}" --uninstall')
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 0)
        winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 0)


def _unregister_windows_uninstaller() -> None:
    if sys.platform != "win32":
        return
    import winreg

    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_REG_PATH)
    except OSError:
        pass


def install_or_update(
    install_dir: Path,
    desktop_shortcut: bool = True,
    start_menu_shortcut: bool = True,
    progress_cb: Optional[Callable[[int, str], None]] = None,
) -> Path:
    """Install or update OnionAggregate into install_dir."""
    if progress_cb:
        progress_cb(10, "Stopping any running OnionAggregate instance...")
    stop_running_main_app()

    payload_exe = get_payload_executable()
    install_dir.mkdir(parents=True, exist_ok=True)
    target_exe = install_dir / MAIN_EXE_NAME

    if progress_cb:
        progress_cb(35, f"Copying {MAIN_EXE_NAME} to {install_dir}...")
    shutil.copy2(payload_exe, target_exe)
    if sys.platform != "win32":
        os.chmod(target_exe, 0o755)

    # Copy the setup/updater/uninstaller executable into install_dir for future updates/uninstall
    setup_target = install_dir / SETUP_EXE_NAME
    if getattr(sys, "frozen", False):
        current_setup = Path(sys.executable).resolve()
        if current_setup != setup_target.resolve():
            if progress_cb:
                progress_cb(55, "Installing updater & uninstaller...")
            shutil.copy2(current_setup, setup_target)
            if sys.platform != "win32":
                os.chmod(setup_target, 0o755)

    if progress_cb:
        progress_cb(70, "Writing installation metadata...")
    meta = {
        "app": APP_NAME,
        "version": APP_VERSION,
        "install_dir": str(install_dir),
        "installed_at": datetime.now(timezone.utc).isoformat(),
    }
    (install_dir / "version.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    if sys.platform == "win32":
        if progress_cb:
            progress_cb(85, "Creating shortcuts and registering uninstaller...")
        if desktop_shortcut:
            _create_windows_shortcut(
                _windows_desktop_dir() / f"{APP_NAME}.lnk",
                target_exe,
                desc=APP_DISPLAY_NAME,
            )
        if start_menu_shortcut:
            sm_dir = _windows_start_menu_dir()
            _create_windows_shortcut(sm_dir / f"{APP_NAME}.lnk", target_exe, desc=APP_DISPLAY_NAME)
            if setup_target.is_file():
                _create_windows_shortcut(
                    sm_dir / f"Update or Uninstall {APP_NAME}.lnk",
                    setup_target,
                    desc=f"Update or Uninstall {APP_NAME}",
                )
        _register_windows_uninstaller(install_dir, setup_target if setup_target.is_file() else target_exe)
    elif sys.platform.startswith("linux"):
        if start_menu_shortcut:
            apps_dir = Path.home() / ".local" / "share" / "applications"
            apps_dir.mkdir(parents=True, exist_ok=True)
            desktop_entry = (
                "[Desktop Entry]\n"
                "Type=Application\n"
                f"Name={APP_NAME}\n"
                f"Comment={APP_DISPLAY_NAME}\n"
                f"Exec={target_exe}\n"
                "Terminal=false\n"
                "Categories=Network;Security;\n"
            )
            (apps_dir / "onion-aggregate.desktop").write_text(desktop_entry, encoding="utf-8")
        if desktop_shortcut:
            desk = Path.home() / "Desktop" / "onion-aggregate.desktop"
            desk.parent.mkdir(parents=True, exist_ok=True)
            desk.write_text(
                "[Desktop Entry]\n"
                "Type=Application\n"
                f"Name={APP_NAME}\n"
                f"Exec={target_exe}\n"
                "Terminal=false\n",
                encoding="utf-8",
            )
            os.chmod(desk, 0o755)

    if progress_cb:
        progress_cb(100, f"{APP_NAME} v{APP_VERSION} installed successfully.")
    return target_exe


def uninstall_app(
    install_dir: Path,
    remove_tor_runtime: bool = True,
    progress_cb: Optional[Callable[[int, str], None]] = None,
) -> bool:
    """Uninstall OnionAggregate, shortcuts, registry entries, and optionally Tor runtime."""
    if progress_cb:
        progress_cb(15, "Stopping running OnionAggregate instances...")
    stop_running_main_app()

    if progress_cb:
        progress_cb(35, "Removing application files...")
    for fname in (MAIN_EXE_NAME, "version.json"):
        p = install_dir / fname
        if p.exists():
            p.unlink(missing_ok=True)

    if sys.platform == "win32":
        if progress_cb:
            progress_cb(55, "Removing shortcuts and Windows registry entry...")
        try:
            (_windows_desktop_dir() / f"{APP_NAME}.lnk").unlink(missing_ok=True)
        except OSError:
            pass
        shutil.rmtree(_windows_start_menu_dir(), ignore_errors=True)
        _unregister_windows_uninstaller()
    elif sys.platform.startswith("linux"):
        (Path.home() / ".local" / "share" / "applications" / "onion-aggregate.desktop").unlink(
            missing_ok=True
        )
        (Path.home() / "Desktop" / "onion-aggregate.desktop").unlink(missing_ok=True)

    if remove_tor_runtime:
        if progress_cb:
            progress_cb(75, "Removing downloaded Tor runtime...")
        tor_dir = get_tor_runtime_dir()
        if tor_dir.exists():
            shutil.rmtree(tor_dir, ignore_errors=True)

    # Check if we are running from inside install_dir (self-uninstall)
    running_inside = False
    if getattr(sys, "frozen", False):
        exe_parent = Path(sys.executable).resolve().parent
        try:
            running_inside = exe_parent == install_dir.resolve()
        except OSError:
            running_inside = False

    if progress_cb:
        progress_cb(90, "Cleaning up installation directory...")

    if running_inside and sys.platform == "win32":
        # Schedule delayed removal of install_dir after Setup.exe exits
        subprocess.Popen(
            ["cmd", "/c", "timeout", "/t", "2", "/nobreak", ">nul", "&", "rmdir", "/s", "/q", str(install_dir)],
            creationflags=subprocess.CREATE_NO_WINDOW,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        setup_copy = install_dir / SETUP_EXE_NAME
        if setup_copy.exists():
            setup_copy.unlink(missing_ok=True)
        if install_dir.exists():
            shutil.rmtree(install_dir, ignore_errors=True)

    if progress_cb:
        progress_cb(100, f"{APP_NAME} uninstalled.")
    return True
