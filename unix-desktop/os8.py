#!/usr/bin/env python3
"""OS8 desktop session and independently launchable applications."""

import argparse
import ast
import datetime
import json
import math
import operator
import os
from pathlib import Path
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk
from urllib.parse import urlsplit

from PIL import Image, ImageDraw, ImageOps, ImageTk

from catalog import APPS, DOCK, FILE_APPS

HERE = Path(__file__).resolve().parent
WALLPAPER = HERE / "wallpaper.png"
if not WALLPAPER.is_file():
    WALLPAPER = HERE.parent / "assets" / "Wallpapers" / "ducks.png"
SCRIPT = str(Path(__file__).resolve())


def xdg_path(variable, default):
    value = Path(os.environ.get(variable) or default)
    return value if value.is_absolute() else Path(default)


CONFIG = xdg_path("XDG_CONFIG_HOME", Path.home() / ".config") / "os8" / "desktop.json"
DATA = xdg_path("XDG_DATA_HOME", Path.home() / ".local" / "share")


def preferences():
    try:
        data = json.loads(CONFIG.read_text(encoding="utf-8"))
        return Path(data["wallpaper"])
    except (OSError, ValueError, KeyError, TypeError):
        return WALLPAPER


def launch(app, path=None):
    args = [sys.executable, SCRIPT, app]
    if path is not None:
        args.extend(("--", str(path)))
    return subprocess.Popen(args)


def run_host(*args):
    if not shutil.which(args[0]):
        raise OSError(f"Install {args[0]} to use this feature.")
    return subprocess.Popen(args)


def show_error(action):
    def callback(*args):
        try:
            return action(*args)
        except (OSError, ValueError, subprocess.SubprocessError, tk.TclError) as error:
            messagebox.showerror("OS8", str(error))
    return callback


def button(parent, label, action, side="left"):
    ttk.Button(parent, text=label, command=show_error(action)).pack(
        side=side, padx=4, pady=4
    )


def bar(root):
    toolbar = ttk.Frame(root, padding=4)
    toolbar.pack(fill="x")
    return toolbar


def field(parent, variable, width):
    widget = ttk.Entry(parent, textvariable=variable, width=width)
    widget.pack(side="left", fill="x", expand=True, padx=5)
    return widget


def text_output(root, content):
    widget = tk.Text(root, wrap="word", padx=12, pady=10)
    scrollbar = ttk.Scrollbar(root, command=widget.yview)
    widget.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    widget.pack(fill="both", expand=True)
    widget.insert("1.0", content)
    widget.configure(state="disabled")


def files(root, initial):
    current = Path.home()
    entries = []
    location = tk.StringVar()
    controls = bar(root)
    listing = tk.Listbox(root, activestyle="none")
    scrollbar = ttk.Scrollbar(root, command=listing.yview)
    listing.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    listing.pack(fill="both", expand=True, padx=(8, 0), pady=(0, 8))

    def navigate(path):
        nonlocal current, entries
        target = Path(path).expanduser().resolve(strict=True)
        children = sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.casefold()))
        current, entries = target, children
        location.set(str(current))
        listing.delete(0, "end")
        for item in entries:
            listing.insert("end", f"{item.name}/" if item.is_dir() else item.name)

    def selected():
        indices = listing.curselection()
        return entries[indices[0]] if indices else None

    def open_selected(_event=None):
        item = selected()
        if item is None:
            return
        if item.is_dir():
            navigate(item)
            return
        suffix = item.suffix.lower()
        Image.init()
        if suffix in Image.EXTENSION:
            launch("images", item)
        elif suffix in {".txt", ".md", ".log"}:
            launch("notes", item)
        elif suffix in {".mp3", ".wav", ".ogg", ".flac", ".m4a"}:
            launch("audio", item)
        else:
            run_host("xdg-open", str(item))

    def new_name(title, initial=""):
        name = simpledialog.askstring(title, "Name", initialvalue=initial, parent=root)
        if name and (Path(name).name != name or name in (".", "..")):
            raise ValueError("Enter a single name.")
        return name

    def mkdir():
        name = new_name("New Folder")
        if name:
            (current / name).mkdir()
            navigate(current)

    def rename():
        item = selected()
        if item is None:
            return
        name = new_name("Rename", item.name)
        if not name or name == item.name:
            return
        target = current / name
        if target.exists() or target.is_symlink():
            raise ValueError(f"{name} already exists.")
        item.rename(target)
        navigate(current)

    button(controls, "Up", lambda: navigate(current.parent))
    address = field(controls, location, 36)
    address.bind("<Return>", show_error(lambda _: navigate(location.get())))
    button(controls, "Go", lambda: navigate(location.get()))
    button(controls, "New Folder", mkdir)
    button(controls, "Rename", rename)
    listing.bind("<Double-1>", show_error(open_selected))
    listing.bind("<Return>", show_error(open_selected))
    navigate(initial or current)


def notes(root, initial):
    path = None
    saved = ""
    controls = bar(root)
    editor = tk.Text(root, undo=True, wrap="word", padx=8, pady=8)
    editor.pack(fill="both", expand=True)

    def contents():
        return editor.get("1.0", "end-1c")

    def confirm():
        return contents() == saved or messagebox.askyesno("Notes", "Discard unsaved changes?")

    def load(source):
        nonlocal path, saved
        saved = source.read_text(encoding="utf-8")
        editor.delete("1.0", "end")
        editor.insert("1.0", saved)
        editor.edit_reset()
        path = source
        root.title(f"Notes — {path.name}")

    def open_file():
        if confirm():
            name = filedialog.askopenfilename(parent=root)
            if name:
                load(Path(name))

    def save(as_new=False):
        nonlocal path, saved
        if as_new or path is None:
            name = filedialog.asksaveasfilename(parent=root, defaultextension=".txt")
            if not name:
                return
            target = Path(name)
        else:
            target = path
        value = contents()
        target.write_text(value, encoding="utf-8")
        saved, path = value, target
        root.title(f"Notes — {path.name}")

    button(controls, "Open", open_file)
    button(controls, "Save", save)
    button(controls, "Save As", lambda: save(True))
    root.bind("<Control-s>", show_error(lambda _: save()))
    root.protocol("WM_DELETE_WINDOW", lambda: root.destroy() if confirm() else None)
    if initial:
        load(Path(initial))
    editor.focus_set()


OPERATORS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
             ast.Div: operator.truediv, ast.Mod: operator.mod}
SIGNS = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def calculate(expression):
    if len(expression) > 160:
        raise ValueError("Expression is too long.")

    def evaluate(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            result = node.value
        elif isinstance(node, ast.UnaryOp) and type(node.op) in SIGNS:
            result = SIGNS[type(node.op)](evaluate(node.operand))
        elif isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
            result = OPERATORS[type(node.op)](evaluate(node.left), evaluate(node.right))
        else:
            raise ValueError("Use numbers, parentheses and arithmetic operators.")
        if abs(result) > 1e100 or not math.isfinite(result):
            raise ValueError("Result is out of range.")
        return result

    try:
        return evaluate(ast.parse(expression, mode="eval").body)
    except (SyntaxError, ArithmeticError) as error:
        raise ValueError(f"Invalid calculation: {error}") from error


def calculator(root, _initial):
    root.geometry("340x350")
    value = tk.StringVar()
    entry = field(bar(root), value, 20)
    keypad = ttk.Frame(root, padding=8)
    keypad.pack(fill="both", expand=True)

    def solve():
        value.set(str(calculate(value.get().strip())))

    def press(key):
        if key == "=":
            solve()
        elif key == "C":
            value.set("")
        elif key == "⌫":
            value.set(value.get()[:-1])
        else:
            value.set(value.get() + key)

    for row, keys in enumerate(("C⌫()", "789/", "456*", "123-", "0.%+", "=")):
        keypad.rowconfigure(row, weight=1)
        for column, key in enumerate(keys):
            keypad.columnconfigure(column, weight=1)
            ttk.Button(keypad, text=key, command=show_error(lambda k=key: press(k))).grid(
                row=row, column=column, sticky="nsew", padx=2, pady=2,
                columnspan=4 if key == "=" else 1
            )
    entry.bind("<Return>", show_error(lambda _: solve()))
    entry.focus_set()


def clock(root, _initial):
    root.geometry("365x185")
    readout = ttk.Label(root, font=("TkDefaultFont", 34), anchor="center")
    readout.pack(expand=True, fill="both")
    date = ttk.Label(root, anchor="center", padding=12)
    date.pack(fill="x")

    def update():
        now = datetime.datetime.now().astimezone()
        readout.configure(text=now.strftime("%H:%M:%S"))
        date.configure(text=now.strftime("%A, %d %B %Y · %Z"))
        root.after(200, update)

    update()


def settings(root, _initial):
    controls = bar(root)
    name = tk.StringVar(value=str(preferences()))
    ttk.Label(root, textvariable=name, wraplength=520, padding=12).pack()

    def save(path):
        with Image.open(path) as image:
            image.verify()
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", dir=CONFIG.parent, delete=False) as tmp:
            json.dump({"wallpaper": str(path)}, tmp)
        temporary = Path(tmp.name)
        try:
            temporary.replace(CONFIG)
        finally:
            temporary.unlink(missing_ok=True)
        name.set(str(path))

    def choose():
        filename = filedialog.askopenfilename(parent=root)
        if filename:
            save(Path(filename))

    button(controls, "Choose Wallpaper", choose)
    button(controls, "Restore Default", lambda: save(WALLPAPER))


def browser(root, _initial):
    ttk.Label(root, text="Open a URL in your system web browser", padding=12).pack()
    controls = bar(root)
    url = tk.StringVar(value="https://")
    entry = field(controls, url, 48)

    def open_url():
        address = url.get().strip()
        parsed = urlsplit(address)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Enter a complete HTTP or HTTPS URL.")
        run_host("xdg-open", address)

    button(controls, "Open", open_url)
    entry.bind("<Return>", show_error(lambda _: open_url()))


def terminal(root, _initial):
    commands = ("x-terminal-emulator", "xfce4-terminal", "xterm")
    command = next((candidate for candidate in commands if shutil.which(candidate)), None)
    if command is None:
        raise OSError("Install xfce4-terminal or xterm to open a terminal.")
    run_host(command)
    root.after_idle(root.destroy)


def images(root, initial, gallery=False):
    controls = bar(root)
    view = ttk.Label(root, anchor="center")
    view.pack(fill="both", expand=True)
    paths = []
    index = 0
    source = None

    def draw(event=None):
        if source is None:
            return
        size = (event.width, event.height) if event else (view.winfo_width(), view.winfo_height())
        frame = ImageOps.contain(source, size)
        view.photo = ImageTk.PhotoImage(frame, master=root)
        view.configure(image=view.photo)

    def show(offset=0):
        nonlocal source, index
        if not paths:
            return
        target = (index + offset) % len(paths)
        with Image.open(paths[target]) as original:
            source = ImageOps.exif_transpose(original).convert("RGBA")
        index = target
        root.title(f"{'Image Gallery' if gallery else 'Image Viewer'} — {paths[index].name}")
        draw()

    def open_path(path):
        nonlocal paths, index
        if gallery:
            Image.init()
            paths = sorted(p for p in Path(path).iterdir()
                           if p.is_file() and p.suffix.lower() in Image.EXTENSION)
            if not paths:
                raise ValueError("There are no supported images in this folder.")
        else:
            paths = [Path(path)]
        index = 0
        show()

    def choose():
        picker = filedialog.askdirectory if gallery else filedialog.askopenfilename
        path = picker(parent=root)
        if path:
            open_path(path)

    button(controls, "Open Folder" if gallery else "Open Image", choose)
    if gallery:
        button(controls, "Previous", lambda: show(-1))
        button(controls, "Next", lambda: show(1))
    view.bind("<Configure>", draw)
    if initial:
        open_path(initial)


def paint(root, _initial):
    toolbar = bar(root)
    canvas = tk.Canvas(root, width=620, height=420, bg="white")
    canvas.pack()
    image = Image.new("RGB", (620, 420), "white")
    drawing = ImageDraw.Draw(image)
    color = "#222222"
    previous = None

    def choose():
        nonlocal color
        selected = colorchooser.askcolor(color, parent=root)[1]
        if selected:
            color = selected

    def draw(event):
        nonlocal previous
        x = max(0, min(event.x, 619))
        y = max(0, min(event.y, 419))
        if previous is not None:
            canvas.create_line(*previous, x, y, fill=color, width=4, capstyle="round")
            drawing.line((*previous, x, y), fill=color, width=4)
        canvas.create_oval(x-2, y-2, x+2, y+2, fill=color, outline="")
        drawing.ellipse((x-2, y-2, x+2, y+2), fill=color)
        previous = (x, y)

    def lift(_):
        nonlocal previous
        previous = None

    def clear():
        canvas.delete("all")
        image.paste("white", (0, 0, *image.size))

    def save():
        path = filedialog.asksaveasfilename(parent=root, defaultextension=".png",
                                            filetypes=[("PNG image", "*.png")])
        if path:
            image.save(path, format="PNG")

    button(toolbar, "Brush Color", choose)
    button(toolbar, "Clear", clear)
    button(toolbar, "Save PNG", save)
    canvas.bind("<Button-1>", draw)
    canvas.bind("<B1-Motion>", draw)
    canvas.bind("<ButtonRelease-1>", lift)


def bowling(root, _initial):
    root.geometry("460x480")
    board = tk.Canvas(root, width=350, height=340, bg="#d8ad78", highlightthickness=0)
    board.pack(expand=True)
    status = tk.StringVar()
    ttk.Label(root, textvariable=status, padding=8).pack()
    ttk.Label(root, text="← → Aim    ↑ ↓ Power    Q/X/E Spin    Space Roll    R Reset").pack(pady=8)
    pins = ((3, 0), (2, 1), (4, 1), (1, 2), (3, 2), (5, 2),
            (0, 3), (2, 3), (4, 3), (6, 3))
    standing = set(pins)
    column, power, spin = 3, 3, 0
    frame, roll, score = 1, 1, 0
    animation = None

    def render(progress=0):
        board.delete("all")
        for x in range(50, 350, 50):
            board.create_line(x, 0, x, 340, fill="#be905e")
        for x, y in standing:
            px, py = 25 + 50*x, 86 - 20*y
            board.create_oval(px-8, py-8, px+8, py+8, fill="white", outline="#9b303d")
        x = 25 + 50 * max(0, min(6, column + progress * spin))
        y = 312 - 223 * progress
        board.create_oval(x-11, y-11, x+11, y+11, fill="#243447", outline="")
        status.set(f"Game over · Score {score}" if frame == 11 else
                   f"Frame {frame} · Roll {roll} · Score {score} · Power {power} · Spin {spin:+}")

    def animate(progress):
        nonlocal animation, frame, roll, score, column, power, spin
        render(progress)
        if progress < 1:
            animation = root.after(23, animate, min(1, progress + (power + 2) / 100))
            return
        impact = max(0, min(6, column + spin))
        knocked = {pin for pin in standing if abs(pin[0] - impact)*2 + pin[1] <= power+1}
        score += len(knocked)
        standing.difference_update(knocked)
        if roll == 1 and standing:
            roll = 2
        else:
            frame, roll = frame+1, 1
            if frame <= 10:
                standing.update(pins)
        column, power, spin = 3, 3, 0
        animation = None
        render()

    def key(event):
        nonlocal frame, roll, score, column, power, spin, animation
        key = event.keysym.lower()
        if key == "r":
            if animation is not None:
                root.after_cancel(animation)
            animation = None
            frame, roll, score = 1, 1, 0
            column, power, spin = 3, 3, 0
            standing.update(pins)
        elif animation is not None or frame > 10:
            return
        elif key in ("space", "return"):
            animate(0)
            return
        elif key in ("left", "right"):
            column = max(0, min(6, column + (1 if key == "right" else -1)))
        elif key in ("up", "down"):
            power = max(2, min(5, power + (1 if key == "up" else -1)))
        elif key in ("q", "x", "e"):
            spin = ("q", "x", "e").index(key) - 1
        render()

    root.bind("<KeyPress>", key)
    render()


def diskimager(root, _initial):
    ttk.Label(root, text="Copy a disk image to a new regular file", padding=12).pack()
    status = ttk.Label(root, padding=12)
    status.pack(side="bottom")

    def copy():
        src = filedialog.askopenfilename(parent=root)
        if not src:
            return
        with open(src, "rb", opener=image_source) as source:
            dst = filedialog.asksaveasfilename(parent=root)
            if not dst:
                return
            with open(dst, "xb") as target:
                try:
                    shutil.copyfileobj(source, target)
                    target.flush()
                    os.fsync(target.fileno())
                except OSError:
                    Path(dst).unlink()
                    raise
        status.configure(text=f"Saved {Path(dst).name}")

    button(bar(root), "Copy Image", copy)


def image_source(path, flags):
    fd = os.open(path, flags | os.O_NONBLOCK)
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        os.close(fd)
        raise ValueError("The source must be a regular file.")
    return fd


def inventory(root, command):
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=True, timeout=5)
        output = result.stdout or "No devices reported."
    except FileNotFoundError:
        output = f"{command[0]} is required to query devices on this host."
    except (subprocess.SubprocessError, OSError) as error:
        output = f"Unable to query the host: {error}"
    text_output(root, output)


def audio(root, initial):
    controls = bar(root)
    status = ttk.Label(root, text="Choose an audio file", padding=12)
    status.pack()
    player = None

    def stop():
        nonlocal player
        if player is not None and player.poll() is None:
            player.terminate()
        player = None
        status.configure(text="Stopped")

    def play(path):
        nonlocal player
        stop()
        source = Path(path).resolve(strict=True)
        if not source.is_file():
            raise ValueError("Choose a regular audio file.")
        player = run_host("ffplay", "-nodisp", "-autoexit", "-loglevel", "error", str(source))
        status.configure(text=source.name)

    def choose():
        path = filedialog.askopenfilename(parent=root)
        if path:
            play(path)

    def close():
        stop()
        root.destroy()

    def monitor():
        nonlocal player
        if player is not None and (code := player.poll()) is not None:
            status.configure(text="Finished" if code == 0 else "Playback failed")
            player = None
        root.after(300, monitor)

    button(controls, "Open Audio", choose)
    button(controls, "Stop", stop)
    root.protocol("WM_DELETE_WINDOW", close)
    if initial:
        play(initial)
    monitor()


def install_launchers():
    from install import write_launchers
    write_launchers(DATA / "applications", [sys.executable, SCRIPT])


def appstore(root, _initial):
    controls = bar(root)
    ttk.Label(controls, text="Bundled applications").pack(side="left")
    button(controls, "Add to Application Menu", install_launchers, "right")
    listing = tk.Listbox(root)
    listing.pack(fill="both", expand=True, padx=8)
    for title, _ in APPS.values():
        listing.insert("end", title)

    def open_selection(_=None):
        selected = listing.curselection()
        if selected:
            launch(tuple(APPS)[selected[0]])

    button(bar(root), "Launch", open_selection)
    listing.bind("<Double-1>", show_error(open_selection))
    listing.bind("<Return>", show_error(open_selection))


def installer(root, _initial):
    text_output(root, "This installer adds OS8 app shortcuts to your account. "
                "To register OS8 as a login session, use the system installation command "
                "in unix-desktop/README.md.")
    button(bar(root), "Install App Shortcuts", install_launchers)


def help_app(root, _initial):
    text_output(root, "OS8 Desktop\n\n"
                "Open Start for your installed apps or pick a dock icon. Use Alt+Tab to switch "
                "windows and Alt+F4 to close the active window. In Settings, choose a "
                "wallpaper. Log out from the desktop panel to return to the login screen.\n\n"
                "Each bundled app can also be opened from the application menu of an "
                "existing desktop or from the os8-<app> command installed system-wide.")


def start_menu(panel):
    try:
        from gi.repository import Gio, GLib
    except ImportError as error:
        raise ValueError("The Start menu needs PyGObject (python3-gi on Debian and Ubuntu).") from error

    launcher = ttk.Menubutton(panel, text="Start")
    menu = tk.Menu(launcher, tearoff=False)

    def open_app(app):
        try:
            if not app.launch([], Gio.AppLaunchContext()):
                raise OSError(f"Could not start {app.get_display_name()}.")
        except GLib.Error as error:
            raise OSError(f"Could not start {app.get_display_name()}: {error.message}") from error

    def run_command():
        command = simpledialog.askstring("Run Command", "Program and arguments", parent=panel)
        if command and (args := shlex.split(command)):
            run_host(*args)

    def refresh():
        menu.delete(0, "end")
        apps = sorted((app for app in Gio.AppInfo.get_all() if app.should_show()),
                      key=lambda app: (app.get_display_name().casefold(), app.get_id() or ""))
        for app in apps:
            menu.add_command(label=app.get_display_name(),
                             command=show_error(lambda entry=app: open_app(entry)))
        if apps:
            menu.add_separator()
        menu.add_command(label="Run Command…", command=show_error(run_command))

    menu.configure(postcommand=refresh)
    launcher.configure(menu=menu)
    launcher.pack(side="left", padx=8, pady=5)


def desktop(root):
    session = os.environ.get("OS8_SESSION") == "1"
    if session:
        root.attributes("-type", "desktop")
        root.geometry(f"{root.winfo_screenwidth()}x{root.winfo_screenheight()}+0+0")
    else:
        root.geometry("1050x680")

    canvas = tk.Canvas(root, bg="#162638", highlightthickness=0)
    canvas.pack(fill="both", expand=True)
    wallpaper = canvas.create_image(0, 0, anchor="nw")
    panel = tk.Toplevel(root) if session else tk.Frame(root)
    if session:
        panel.attributes("-type", "dock")
        panel.attributes("-topmost", True)
        panel.geometry(f"{root.winfo_screenwidth()}x48+0+{root.winfo_screenheight()-48}")
        panel.protocol("WM_DELETE_WINDOW", lambda: None)
        panel.title("OS8 Desktop Dock")

        def reserve_dock_space(event):
            if event.widget is panel and shutil.which("xprop"):
                subprocess.run(("xprop", "-name", panel.title(),
                                "-f", "_NET_WM_STRUT", "32c",
                                "-set", "_NET_WM_STRUT", "0, 0, 0, 48"),
                               check=False, capture_output=True)

        panel.bind("<Map>", reserve_dock_space)
    else:
        panel.pack(fill="x")

    start_menu(panel)
    for app in DOCK:
        button(panel, APPS[app][0], lambda name=app: launch(name))
    button(panel, "Log Out" if session else "Close", root.destroy, "right")
    date = ttk.Label(panel, padding=(10, 0))
    date.pack(side="right")
    last_wallpaper = None
    last_modified = None
    source = None

    def draw(_=None):
        if source is None:
            return
        size = (max(1, canvas.winfo_width()), max(1, canvas.winfo_height()))
        image = ImageOps.fit(source, size, method=Image.Resampling.LANCZOS)
        canvas.photo = ImageTk.PhotoImage(image, master=root)
        canvas.itemconfigure(wallpaper, image=canvas.photo)

    def update():
        nonlocal source, last_wallpaper, last_modified
        date.configure(text=datetime.datetime.now().strftime("%a %H:%M"))
        selected = preferences()
        try:
            modified = selected.stat().st_mtime_ns
        except OSError:
            modified = None
        if selected != last_wallpaper or modified != last_modified:
            source = None
            for candidate in (selected, WALLPAPER):
                try:
                    with Image.open(candidate) as image:
                        source = ImageOps.exif_transpose(image).convert("RGB")
                    break
                except (OSError, ValueError, Image.DecompressionBombError):
                    continue
            if source is None:
                canvas.itemconfigure(wallpaper, image="")
            else:
                draw()
            last_wallpaper, last_modified = selected, modified
        root.after(1000, update)

    canvas.bind("<Configure>", draw)
    update()


HANDLERS = {
    "terminal": terminal, "files": files, "calculator": calculator, "notes": notes,
    "settings": settings, "clock": clock, "bowling": bowling, "help": help_app,
    "browser": browser, "appstore": appstore, "diskimager": diskimager,
    "partitions": lambda root, _: inventory(root, ("lsblk", "-o", "NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT")),
    "devices": lambda root, _: inventory(root, ("lspci", "-nn")),
    "images": images, "gallery": lambda root, path: images(root, path, gallery=True),
    "paint": paint, "audio": audio, "installer": installer,
    "about": lambda root, _: text_output(root, "OS8 Desktop\nUnix/X11 edition\n\nCopyright © 2026 Benno111"),
}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", choices=("desktop", *APPS), nargs="?", default="desktop")
    parser.add_argument("path", nargs="?")
    args = parser.parse_args(argv)
    if args.path is not None and args.app not in FILE_APPS:
        parser.error(f"{args.app} does not accept a file or directory")
    try:
        root = tk.Tk(className="OS8" + args.app.capitalize())
    except tk.TclError as error:
        parser.exit(1, f"OS8 requires a graphical display: {error}\n")
    root.title("OS8 Desktop" if args.app == "desktop" else APPS[args.app][0])
    root.geometry("640x440")
    try:
        if args.app == "desktop":
            desktop(root)
        else:
            HANDLERS[args.app](root, args.path)
    except (OSError, ValueError, tk.TclError) as error:
        messagebox.showerror(root.title(), str(error), parent=root)
        root.destroy()
        return 1
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
