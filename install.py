#!/usr/bin/env python3
"""Install or remove the local Omarchy plugin."""

import argparse
from datetime import datetime
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time


PLUGIN_ID = "mbinder.mouse-jiggler"


def command(*args):
    return subprocess.run(args, check=True, text=True, capture_output=True, timeout=15).stdout.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--remove", action="store_true")
    args = parser.parse_args()
    base = Path(__file__).resolve().parent
    home = Path.home()
    target = home / ".config/omarchy/plugins" / PLUGIN_ID
    updating = target.exists()
    backup = home / ".local/state/mouse-jiggler/backups" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    backup.mkdir(parents=True)
    config = home / ".config/omarchy/shell.json"
    if config.exists():
        shutil.copy2(config, backup / "shell.json")
    if target.exists():
        if target.is_symlink():
            raise RuntimeError("Refusing to replace a symlink")
        shutil.copytree(target, backup / "plugin")
    if args.remove:
        command("omarchy-shell", PLUGIN_ID, "stop")
        command("omarchy", "plugin", "disable", PLUGIN_ID)
        if target.exists():
            shutil.rmtree(target)
        command("omarchy-shell", "shell", "rescanPlugins")
        print(f"Plugin entfernt. Sicherung: {backup}")
        return
    command("omarchy", "plugin", "validate", str(base / "plugin"))
    target.parent.mkdir(parents=True, exist_ok=True)
    # Prepare the complete plugin outside the watched directory, on the same filesystem.
    with tempfile.TemporaryDirectory(prefix=".mouse-jiggler-", dir=target.parent.parent) as temp:
        staged = Path(temp) / PLUGIN_ID
        shutil.copytree(base / "plugin", staged, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        previous = Path(temp) / "previous"
        if target.exists():
            try:
                command("omarchy-shell", PLUGIN_ID, "stop")
            except subprocess.CalledProcessError:
                pass
            target.rename(previous)
        try:
            staged.rename(target)
        except OSError:
            if previous.exists():
                previous.rename(target)
            raise
    command("omarchy", "plugin", "validate", str(target))
    command("omarchy-shell", "shell", "rescanPlugins")
    last_error = None
    for _ in range(10):
        try:
            print(command("omarchy", "plugin", "enable", PLUGIN_ID, "--section", "right"))
            last_error = None
            break
        except subprocess.CalledProcessError as error:
            last_error = error
            time.sleep(0.3)
    if last_error:
        raise last_error
    if updating:
        # A component can remain cached in the long-lived QML engine after a plugin rescan.
        subprocess.run(["omarchy", "restart", "shell"], check=True, timeout=60)
    expected_version = json.loads((base / "plugin/manifest.json").read_text())["version"]
    for _ in range(15):
        try:
            status = json.loads(command("omarchy-shell", PLUGIN_ID, "status"))
            if status.get("version") == expected_version:
                break
        except (subprocess.SubprocessError, ValueError):
            pass
        time.sleep(0.3)
    else:
        raise RuntimeError("Plugin installed but its service did not become ready")
    print(f"Installiert: {target}\nSicherung: {backup}")


if __name__ == "__main__":
    main()
