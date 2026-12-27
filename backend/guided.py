"""Optional Windows setup, scoped to the current user's profile."""

import os
import subprocess
from pathlib import Path
from revo_link import EXE


def candidates(home):
    result = []
    for directory in (home / "RevolutionMacro", home / "Downloads", home / "Desktop"):
        try:
            result.extend(
                sorted(
                    p
                    for p in directory.iterdir()
                    if EXE.fullmatch(p.name) and p.is_file() and not p.is_symlink()
                )
            )
        except OSError:
            continue
    return result


def destination(source, home):
    source = Path(source)
    if (
        not source.is_absolute()
        or not EXE.fullmatch(source.name)
        or not source.is_file()
        or source.is_symlink()
    ):
        raise ValueError("Choose your trusted RevolutionMacro.exe or a numbered copy.")
    if source.parent not in (home / "Downloads", home / "Desktop"):
        return source
    return home / "RevolutionMacro" / "RevolutionMacro.exe"


def prepare(source, home):
    """Copy only the confirmed file. Never overwrite another build."""
    target = destination(source, home)
    if target != source:
        target.parent.mkdir(exist_ok=True)
        if target.exists():
            raise FileExistsError(
                f"An installation already exists. Choose {target} or update it first."
            )
        # CopyFileW preserves NTFS streams including the download security zone.
        import ctypes

        if not ctypes.windll.kernel32.CopyFileW(str(source), str(target), True):
            raise ctypes.WinError()
    return target


def shortcut(root, existing_only=False, *, app=None):
    # WScript resolves the redirected Desktop as well as the standard location.
    command = """
    $ErrorActionPreference = 'Stop'
    $shell = New-Object -ComObject WScript.Shell
    $desktop = [Environment]::GetFolderPath('DesktopDirectory')
    $free = $null
    $found = $false
    foreach ($name in @('Dashboard.lnk', 'Dashboard - Revolution.lnk')) {
        $path = Join-Path $desktop $name
        if (Test-Path -LiteralPath $path) {
            $link = $shell.CreateShortcut($path)
            if ($link.TargetPath -eq $env:DASHBOARD_START) {
                $link.IconLocation = $env:DASHBOARD_ICON
                $link.Save()
                $found = $true
            }
        } elseif (!$free) { $free = $path }
    }
    if ($found -or $env:DASHBOARD_EXISTING_ONLY -eq "1") {exit 0}
    if (!$free) {exit 2}
    $link = $shell.CreateShortcut($free)
    $link.TargetPath = $env:DASHBOARD_START
    $link.IconLocation = $env:DASHBOARD_ICON
    $link.WorkingDirectory = $env:DASHBOARD_DIR
    $link.Description = 'Open Dashboard and the linked Revolution installation'
    $link.Save()
    """
    shell = (
        Path(os.environ["SystemRoot"])
        / "System32"
        / "WindowsPowerShell"
        / "v1.0"
        / "powershell.exe"
    )
    subprocess.run(
        [str(shell), "-NoProfile", "-NonInteractive", "-Command", command],
        creationflags=subprocess.CREATE_NO_WINDOW,
        timeout=12,
        check=True,
        env={
            **os.environ,
            "DASHBOARD_START": str(root / "start.bat"),
            "DASHBOARD_DIR": str(root),
            "DASHBOARD_EXISTING_ONLY": "1" if existing_only else "0",
            "DASHBOARD_ICON": str((app or root) / "backend/dashboard.ico"),
        },
    )
