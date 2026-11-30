#!/usr/bin/env python3
"""Stage OS8 files and freedesktop launchers under a Unix install prefix."""

import argparse
from pathlib import Path
import shlex
import shutil
import tempfile

from catalog import APPS, FILE_APPS

HERE = Path(__file__).resolve().parent


def exec_argument(value):
    # Desktop entry string escapes are decoded before Exec tokenization.
    token = "".join("\\" + char if char in '\\"$`' else char for char in value)
    token = token.replace("%", "%%").replace("\\", "\\\\")
    return f'"{token}"'


def write_entry(path, title, command, category=None, field_code=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    arguments = " ".join(map(exec_argument, command))
    content = f"[Desktop Entry]\nType=Application\nName={title}\nExec={arguments}{field_code}\n"
    if category:
        content += f"Categories={category}\nTerminal=false\n"
    path.write_text(content, encoding="utf-8")


def write_launchers(destination, command):
    for app, (title, category) in APPS.items():
        field_code = ""
        if app in FILE_APPS:
            # A field code may expand to zero arguments. The '--' remains valid.
            field_code = " -- %f"
        write_entry(destination / f"org.os8.{app}.desktop", f"OS8 {title}",
                    [*command, app], category, field_code)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prefix", type=Path, default=Path("/usr/local"))
    parser.add_argument("--destdir", type=Path, default=Path("/"))
    parser.add_argument("--apps-only", action="store_true",
                        help="install system-wide apps without registering the OS8 session")
    args = parser.parse_args()
    prefix = args.prefix
    if not prefix.is_absolute() or ".." in prefix.parts or "\n" in str(prefix):
        parser.error("--prefix must be an absolute path without '..' or newlines")
    desktop = HERE / "os8-desktop"
    if not args.apps_only and not desktop.is_file():
        parser.error("build the C desktop first with make -C unix-desktop")
    stage = args.destdir / prefix.relative_to("/")
    library = stage / "lib" / "os8-desktop"
    binary = stage / "bin"
    share = stage / "share"
    for directory in (library, binary):
        directory.mkdir(parents=True, exist_ok=True)
    for name in ("os8.py", "catalog.py", "install.py"):
        shutil.copyfile(HERE / name, library / name)
    wallpaper = HERE.parent / "assets" / "Wallpapers" / "ducks.png"
    shutil.copyfile(wallpaper, library / "wallpaper.png")
    script = shlex.quote(str(prefix / "lib" / "os8-desktop" / "os8.py"))
    for app in APPS:
        wrapper = binary / f"os8-{app}"
        wrapper.write_text(f'#!/bin/sh\nexec python3 {script} {app} "$@"\n', encoding="utf-8")
        wrapper.chmod(0o755)
    write_launchers(share / "applications", ["python3", str(prefix / "lib" / "os8-desktop" / "os8.py")])
    if not args.apps_only:
        # Replace the previous executable atomically, even while a session is running.
        with tempfile.TemporaryDirectory(dir=binary) as directory:
            staged = Path(directory) / desktop.name
            shutil.copyfile(desktop, staged)
            staged.chmod(0o755)
            staged.replace(binary / desktop.name)
        session = binary / "os8-session"
        session.write_text((HERE / "session.sh").read_text(encoding="utf-8").replace(
            "@OS8_DESKTOP@", shlex.quote(str(prefix / "bin" / "os8-desktop"))
        ), encoding="utf-8")
        session.chmod(0o755)
        write_entry(share / "xsessions" / "os8.desktop", "OS8 Desktop",
                    [str(prefix / "bin" / "os8-session")])


if __name__ == "__main__":
    main()
