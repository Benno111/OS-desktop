"""Applications shipped with OS8 Desktop."""

APPS = {
    "terminal": ("Terminal", "System;TerminalEmulator;"),
    "files": ("Files", "System;FileTools;FileManager;"),
    "calculator": ("Calculator", "Utility;Calculator;"),
    "notes": ("Notes", "Utility;TextEditor;"),
    "settings": ("Settings", "Settings;"),
    "clock": ("Clock", "Utility;Clock;"),
    "bowling": ("Bowling", "Game;SportsGame;"),
    "help": ("Help", "Utility;Documentation;"),
    "browser": ("Browser", "Network;WebBrowser;"),
    "appstore": ("App Store", "System;"),
    "diskimager": ("Disk Imager", "System;"),
    "partitions": ("Partition Manager", "System;"),
    "devices": ("Device Manager", "System;"),
    "images": ("Image Viewer", "Graphics;Viewer;"),
    "gallery": ("Image Gallery", "Graphics;Viewer;"),
    "paint": ("Paint", "Graphics;2DGraphics;"),
    "audio": ("Audio Player", "AudioVideo;Audio;Player;"),
    "installer": ("Installer", "System;"),
    "about": ("About", "Utility;"),
}
FILE_APPS = {"files", "notes", "images", "gallery", "audio"}
DOCK = ("files", "terminal", "notes", "calculator", "appstore")
