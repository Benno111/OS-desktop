# OS8 Desktop for Unix

OS8 Desktop is a C/GTK 3 shell for X11 with an application menu, dock, clock,
wallpaper settings, and independent application processes. Xfwm4 supplies
window decorations, workspaces, and keyboard shortcuts. You can also run the
desktop shell in a window within your current session.

## Run from source

Build the shell with a C compiler, Make, pkg-config, and the GTK 3 and
JSON-GLib development libraries. On Debian and Ubuntu, install
`build-essential pkg-config libgtk-3-dev libjson-glib-dev`. The standalone
apps use Python 3.9 or newer with Tk and Pillow 9.1 or newer
(`python3-tk` and `python3-pil.imagetk` on Debian and Ubuntu).

```sh
make -C unix-desktop
./unix-desktop/os8-desktop
python3 unix-desktop/os8.py notes -- ./README.md
python3 unix-desktop/os8.py --help
```

## Download a prebuilt bundle

In the repository's **Actions** tab, open a successful **OS8 Desktop Bundle**
run and download the `os8-desktop-linux-x86_64` artifact. Extract the artifact
and then the ZIP inside it. The bundle targets Ubuntu 24.04 x86-64 and uses
the system's GTK 3 and JSON-GLib runtime libraries. The login session and
standalone apps use the dependencies listed below.

From the extracted `os8-desktop-linux-x86_64` directory, run the prebuilt
shell with `./unix-desktop/os8-desktop` or install it system-wide with
`sudo python3 unix-desktop/install.py --prefix /usr`.

## Install

Install `xfwm4` for the X11 session. A display manager that
supports X11 sessions, such as LightDM, is needed for a graphical login.
Terminal uses `x-terminal-emulator`, `xfce4-terminal`, or `xterm`.
Files and Browser use `xdg-open` from `xdg-utils`. Audio Player uses `ffplay`
from FFmpeg. Partition Manager and Device Manager use `lsblk` and `lspci`,
respectively.

```sh
make -C unix-desktop
sudo python3 unix-desktop/install.py --prefix /usr
```

Select **OS8 Desktop** at the login screen or run `os8-desktop` for the
windowed shell. The installer places a session entry in `/usr/share/xsessions`
and registers each OS8 app for all users in `/usr/share/applications`. Open
those apps from any desktop that uses freedesktop launchers, or run their
commands, such as `os8-notes`.

To install just the system-wide apps on an existing desktop, run the
installer with `--apps-only`. This mode needs only the app dependencies.

```sh
sudo python3 unix-desktop/install.py --prefix /usr --apps-only
```

For packaging, pass `--destdir` to stage files under a separate root. For
per-user app shortcuts without a system install, run the Installer or App
Store from the source checkout. Keep that checkout at the same path while
using the shortcuts.

## Start menu

Start lists the signed-in user's freedesktop applications from
`XDG_DATA_HOME` and `XDG_DATA_DIRS`. It includes system apps and per-user
launchers, applies desktop visibility rules and per-user overrides, and
refreshes when opened. Use **Run Command** to open an X11 program without
a menu entry. Programs run as the signed-in user on the session's X11 display.

## App coverage

The current kernel dock catalog contains Terminal, Files, Calculator, Notes,
Settings, Clock, Bowling (internally called `snake`), Help, Browser, App Store,
and Disk Imager. The Unix build also includes the Image Viewer, Image Gallery,
Paint, Audio Player, Installer, Partition Manager, Device Manager, and About.

The host apps use your account's filesystem and settings. Wallpaper
preferences live in `${XDG_CONFIG_HOME:-$HOME/.config}/os8/desktop.json`.
Use an image format supported by the host's GTK image loaders, such as PNG
or JPEG, for wallpaper.
Disk Imager copies images to new regular files. Partition Manager and Device
Manager show read-only host inventories. Installer adds host application
shortcuts. The original OS8 boot image installer, storage formatting,
hardware settings, and package model are features of the kernel build.

Linux/X11 is the tested target. A BSD X11 host can try the Python apps with
equivalent dependencies. Device tools and session integration vary by host.
Wayland login sessions and macOS desktop integration are outside this port.
