#!/usr/bin/env python3
"""
METAL GEAR MASTER LAUNCHER - Steam Deck / Windows edition

Cross-platform Tkinter launcher with Pillow support.
The launcher prefers a bundled Pillow build for the current operating system,
then falls back to a normal system Pillow installation.
"""

import os
import sys
import random
import shutil
import subprocess
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox
import json
import re
import threading
import queue

# Optional SDL controller support for standalone Windows launches.
# pygame/SDL can see DirectInput and XInput devices without Steam Input.
try:
    import pygame
except Exception:
    pygame = None

PYGAME_FROZEN = bool(getattr(sys, "frozen", False)) if "sys" in globals() else False

# Optional SDL2 GameController API.  This gives Windows standalone launches
# a standardized mapping for D-pad, shoulders, Start and A across controllers.
try:
    if pygame is not None:
        import pygame.joystick
        import pygame.event
        from pygame._sdl2 import controller as pygame_controller_api
    else:
        pygame_controller_api = None
except Exception:
    pygame_controller_api = None
import math
import time
import glob
import struct
import ctypes
from pathlib import Path

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BACKGROUND_DIR = os.path.join(BASE_DIR, "backgrounds")

# Pillow loader: prefer the bundled copy for this operating system,
# then fall back to a normal system Pillow installation.
# This keeps the launcher portable while also allowing a normal Windows
# Python + Pillow installation to work if the bundled Windows runtime is absent.
import platform

_SYSTEM = platform.system().lower()
if _SYSTEM == "windows":
    _BUNDLED_PIL_DIR = os.path.join(BASE_DIR if "BASE_DIR" in globals() else os.path.dirname(os.path.abspath(__file__)), "python_lib", "windows")
elif _SYSTEM == "linux":
    _BUNDLED_PIL_DIR = os.path.join(BASE_DIR if "BASE_DIR" in globals() else os.path.dirname(os.path.abspath(__file__)), "python_lib", "linux")
else:
    _BUNDLED_PIL_DIR = os.path.join(BASE_DIR if "BASE_DIR" in globals() else os.path.dirname(os.path.abspath(__file__)), "python_lib", _SYSTEM)

if os.path.isdir(_BUNDLED_PIL_DIR):
    import sys
    sys.path.insert(0, _BUNDLED_PIL_DIR)

try:
    from PIL import Image, ImageEnhance, ImageFilter, ImageTk
except ImportError as error:
    raise SystemExit(
        "Pillow could not be loaded. The launcher first tried its bundled Pillow "
        "for this operating system, then the system Python installation. "
        "Use the complete portable package or install Pillow for your Python version."
    ) from error

BASE_WIDTH = 1280
BASE_HEIGHT = 720
SCANLINE_OPACITY = 0.35  # 0.0 = off, 1.0 = strongest
SCANLINE_DARKNESS = 0.50  # 0.0 = original green-grey, 1.0 = black
TITLE_GROUP_GAP = 20  # visible gap between METAL GEAR and MASTER LAUNCHER
TITLE_METAL_GEAR_SIZE = 30
TITLE_MASTER_LAUNCHER_SIZE = 24
PANEL_RADIUS = 6
HIDE_BUTTON_RECT = (750, 78, 990, 110)
FOLDERS_BUTTON_RECT = (1000, 78, 1250, 110)

# Background image scale relative to the 1280x720 viewport.
# Change this one value to make the moving background larger or smaller.
BACKGROUND_SCALE = 1.35

# Background movement / appearance settings.
# These are the main easy-to-find controls for the moving background.
BACKGROUND_SPEED_MIN = 10.0      # pixels per second
BACKGROUND_SPEED_MAX = 22.0      # pixels per second
BACKGROUND_UPDATE_MS = 33        # ~60 FPS; lower = smoother, higher = lighter CPU use
BACKGROUND_DARKNESS = 0.28       # 0.0 = normal, 1.0 = fully dark
BACKGROUND_BLUR = 3             # Gaussian blur radius; 0 = off
BACKGROUND_RENDER_SCALE = 1        # Keep memory use low on Steam Deck; 1 is stable and sufficient
BACKGROUND_CACHE_SIZE = 10        # Cache every game background at launch so scrolling never processes images

BLACK = "#040607"
WHITE = "#DCE1DC"
GREY = "#87918C"
LIGHT_GREY = "#AFB4AE"
DARK_GREY = "#191E1D"
GREEN = "#96BE96"
DARK_GREEN = "#3C5A41"
BRIGHT_GREEN = "#BEE1B4"
INFO_BG = "#080B0B"

GAMES = [
    {
        "name": "METAL GEAR",
        "steam": "2131680",
        "image": "metal_gear.png",
        "collection": "VOL.1",
        "story": 5,
        "release": 1,
        "collection_order": 1,
        "description": "The original Metal Gear.",
        "operative": "SOLID SNAKE",
        "location": "OUTER HEAVEN",
    },
    {
        "name": "METAL GEAR 2: SOLID SNAKE",
        "steam": "2131680",
        "image": "metal_gear_2.png",
        "collection": "VOL.1",
        "story": 6,
        "release": 2,
        "collection_order": 2,
        "description": "The original Metal Gear 2: Solid Snake.",
        "operative": "SOLID SNAKE",
        "location": "ZANZIBAR LAND",
    },
    {
        "name": "METAL GEAR SOLID",
        "steam": "2131630",
        "image": "mgs.png",
        "collection": "VOL.1",
        "story": 7,
        "release": 3,
        "collection_order": 3,
        "description": "The FOXHOUND incident at Shadow Moses.",
        "operative": "SOLID SNAKE",
        "location": "SHADOW MOSES",
    },
    {
        "name": "METAL GEAR SOLID 2",
        "steam": "2131640",
        "image": "mgs2.png",
        "collection": "VOL.1",
        "story": 8,
        "release": 4,
        "collection_order": 4,
        "description": "The Big Shell incident.",
        "operative": "RAIDEN / SOLID SNAKE",
        "location": "BIG SHELL",
    },
    {
        "name": "METAL GEAR SOLID 3",
        "steam": "2131650",
        "image": "mgs3.png",
        "collection": "VOL.1",
        "story": 1,
        "release": 5,
        "collection_order": 5,
        "description": "The origin of Big Boss.",
        "operative": "NAKED SNAKE",
        "location": "TSELiNOYARSK",
    },
    {
        "name": "METAL GEAR SOLID: PEACE WALKER",
        "steam": "2492660",
        "image": "peace_walker.png",
        "collection": "VOL.2",
        "story": 2,
        "release": 6,
        "collection_order": 6,
        "description": "The rise of Big Boss and the formation of his private army.",
        "operative": "BIG BOSS",
        "location": "COSTA RICA",
    },
    {
        "name": "METAL GEAR SOLID 4",
        "steam": "2492670",
        "image": "mgs4.png",
        "collection": "VOL.2",
        "story": 9,
        "release": 7,
        "collection_order": 7,
        "description": "Old Snake's final mission.",
        "operative": "SOLID SNAKE",
        "location": "GLOBAL",
    },
    {
        "name": "METAL GEAR: GHOST BABEL",
        # Ghost Babel is delivered through the Vol.2 Bonus Content app.
        "steam": "3036720",
        "image": "ghost_babel.png",
        "collection": "VOL.2",
        "story": 10,
        "release": 8,
        "collection_order": 8,
        "description": "Vol.2 bonus content: an alternate Metal Gear timeline.",
        "operative": "SOLID SNAKE",
        "location": "GALZBURG",
    },
    {
        "name": "METAL GEAR SOLID V: GROUND ZEROES",
        "steam": "311340",
        "image": "ground_zeroes.png",
        "collection": "OTHER",
        "story": 3,
        "release": 9,
        "collection_order": 9,
        "description": "The Ground Zeroes operation.",
        "operative": "BIG BOSS",
        "location": "CAMP OMEGA",
    },
    {
        "name": "METAL GEAR SOLID V: THE PHANTOM PAIN",
        "steam": "287700",
        "image": "phantom_pain.png",
        "collection": "OTHER",
        "story": 4,
        "release": 10,
        "collection_order": 10,
        "description": "A phantom's journey through Afghanistan and Africa.",
        "operative": "VENOM SNAKE",
        "location": "AFGHANISTAN / AFRICA",
    },
]

# Executables that identify each game's install folder when scanning.
# Names come from the Master Collection versions on Steam (as used by the
# MGSHDFix / MGSM2Fix community fixes), the MGSV PC releases, and the older
# PC ports (Metal Gear Tri-Pack: MGS Integral and MGS2 Substance).
# Matching is case-insensitive; the first name listed is preferred.
# MG and MG2 share one executable in the Master Collection.
GAME_EXECUTABLES = {
    "METAL GEAR": ["METAL GEAR.exe", "MetalGear.exe"],
    "METAL GEAR 2: SOLID SNAKE": ["METAL GEAR.exe"],
    "METAL GEAR SOLID": ["METAL GEAR SOLID.exe", "mgsi.exe"],
    "METAL GEAR SOLID 2": ["METAL GEAR SOLID2.exe", "mgs2_sse.exe"],
    "METAL GEAR SOLID 3": ["METAL GEAR SOLID3.exe"],
    "METAL GEAR SOLID: PEACE WALKER": ["METAL GEAR SOLID PEACE WALKER.exe"],
    "METAL GEAR SOLID 4": ["mgs4.exe"],
    "METAL GEAR: GHOST BABEL": ["MGS MC2 Bonus Content.exe"],
    "METAL GEAR SOLID V: GROUND ZEROES": ["MgsGroundZeroes.exe"],
    "METAL GEAR SOLID V: THE PHANTOM PAIN": ["mgsvtpp.exe"],
}

# Folder names never worth descending into while scanning.
SCAN_SKIP_DIRS = {
    "$recycle.bin", "system volume information", "windows", "winsxs",
    "node_modules", ".git", ".svn", ".cache", "__pycache__",
    "proc", "sys", "dev", "run", "shadercache",
}

STORY_ORDER = [
    "METAL GEAR SOLID 3",
    "METAL GEAR SOLID: PEACE WALKER",
    "METAL GEAR SOLID V: GROUND ZEROES",
    "METAL GEAR SOLID V: THE PHANTOM PAIN",
    "METAL GEAR",
    "METAL GEAR 2: SOLID SNAKE",
    "METAL GEAR SOLID",
    "METAL GEAR SOLID 2",
    "METAL GEAR SOLID 4",
    "METAL GEAR: GHOST BABEL",
]


class Launcher:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("METAL GEAR MASTER LAUNCHER")
        self.root.attributes("-fullscreen", True)
        self.root.configure(bg=BLACK)
        self.root.geometry("1280x720")
        self.root.minsize(900, 560)

        self.fullscreen = False
        self.filter_names = ["ALL", "VOL.1", "VOL.2", "OTHER"]
        self.filter_index = 0
        self.sort_modes = [
            "STORY ORDER",
            "ORIGINAL RELEASE",
            "COLLECTION ORDER",
            "ALPHABETICAL",
        ]
        self.sort_index = 0

        self.selected = 0
        self.scroll_offset = 0
        self.visible_rows = 7
        self.hover_index = None
        self.mouse_selected_once = False

        # Input detection. Tkinter receives keyboard input, while Steam Deck
        # Game Mode controllers are read directly from Linux input devices.
        self.input_mode = "KEYBOARD"
        self.last_input_time = time.monotonic()

        # Controller identity / hot-swap state.
        self.controller_connected = False
        self.controller_name = "NO CONTROLLER"
        self.controller_guid = ""
        self.controller_source = "NONE"
        self.controller_imported = False
        self.controller_mapping = {}
        self._controller_hotplug_signature = None
        self._controller_last_scan = 0.0

        # Windows SDL controller I/O is isolated from Tkinter. A USB/HID
        # disconnect can block inside SDL/Windows for a while; doing that on
        # the Tk main thread freezes keyboard, drawing and shutdown.
        self._controller_worker_thread = None
        self._controller_worker_stop = threading.Event()
        self._controller_worker_queue = queue.Queue()
        self._controller_worker_started = False
        self._imported_controller_mappings = {}
        # Runtime mappings must be writable. In a PyInstaller one-file EXE,
        # bundled files are extracted to a temporary _MEI folder and are
        # deleted when the EXE exits, so persistent imports live beside the EXE.
        # A bundled controller_mappings.json can still be supplied as the
        # read-only default database at build time.
        if getattr(sys, "frozen", False):
            self._controller_mapping_file = os.path.join(
                os.path.dirname(os.path.abspath(sys.executable)),
                "controller_mappings.json",
            )
            self._controller_embedded_mapping_file = os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                "controller_mappings.json",
            )
        else:
            self._controller_mapping_file = os.path.join(BASE_DIR, "controller_mappings.json")
            self._controller_embedded_mapping_file = self._controller_mapping_file
        self._load_imported_controller_mappings()

        # Persistent launcher options (hide uninstalled games, extra game
        # installation folders). Stored beside the EXE / script so they
        # survive restarts, exactly like controller_mappings.json.
        if getattr(sys, "frozen", False):
            self._settings_file = os.path.join(
                os.path.dirname(os.path.abspath(sys.executable)),
                "launcher_settings.json",
            )
        else:
            self._settings_file = os.path.join(BASE_DIR, "launcher_settings.json")
        self.hide_uninstalled = False
        # Extra Steam library roots (folders that contain "steamapps").
        self.custom_library_dirs = []
        # Manually assigned per-game installation folders: {game name: path}.
        self.custom_game_dirs = {}
        # Executables chosen by hand for a game: {game name: exe path}.
        # A chosen exe wins over scanned folders and Steam.
        self.custom_game_exes = {}
        # "games" (main list) or "folders" (Game Folders page).
        self.page = "games"
        self.fp = None
        self.last_browse_dir = None
        self._fit_fonts = {}
        self._scan_state = None
        self.steam_installed = {}
        # Short on-screen message (e.g. a failed launch): (text, expiry time).
        self._notice = None
        self._load_settings()

        self._linux_input_devices = []
        self._linux_js_devices = []
        self._linux_input_states = {}
        self._linux_js_buttons = {}
        self._linux_js_axes = {}
        self._windows_xinput = None
        self._windows_xinput_state = None
        self._windows_joygetposex = None
        self._windows_joy_id = None
        self._last_windows_joy_buttons = 0
        self._last_windows_joy_pov = 0xFFFF
        self._windows_joy_calibrated = False
        self._windows_joy_xmin = 0
        self._windows_joy_xmax = 65535
        self._windows_joy_ymin = 0
        self._windows_joy_ymax = 65535
        self._windows_joy_center_x = 32767
        self._windows_joy_center_y = 32767
        self._last_controller_buttons = [0, 0, 0, 0]
        self._last_controller_dpad = 0
        self._controller_axis_state = {"up": False, "down": False, "left": False, "right": False}
        self._windows_pygame_joystick = None
        self._windows_pygame_ready = False
        self._windows_pygame_hat = (0, 0)
        self._windows_pygame_axes = {"up": False, "down": False, "left": False, "right": False}
        self._windows_pygame_axis_center = (0.0, 0.0)
        self._windows_pygame_button_state = {}
        self._windows_pygame_instance_id = None
        self._windows_sdl_controller = None
        self._windows_sdl_controller_ready = False
        self._windows_sdl_button_state = {}
        self._windows_sdl_axis_state = {"up": False, "down": False, "left": False, "right": False}

        self.images = {}
        self.art_images = {}
        self.art_display_cache = {}
        self.display_images = {}
        # Installation status is detected from Steam app manifests.
        # A tick means the Steam app containing the game is installed;
        # a question mark means it is not detected (or has no Steam app).
        self.install_status = {}
        self.background_images = {}
        self.background_processed = None
        self.background_photo = None
        self.background_canvas_id = None
        self.background_base_id = None
        self.background_cache = {}
        self.background_cache_order = []
        self.background_display_cache = {}
        self.background_display_scale = None
        self.active_background = None
        self.background_x = 0.0
        self.background_y = 0.0
        self.background_dx = 0.0
        self.background_dy = 0.0
        self.background_last_time = None
        self.background_pause_until = 0.0
        self._draw_pending = False
        self.background_motion_limit_x = 140
        self.background_motion_limit_y = 90

        self.canvas = tk.Canvas(
            self.root,
            bg=BLACK,
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack(fill="both", expand=True)

        self.bind_events()
        self.load_images()
        self.refresh_install_status()
        self.rebuild_games()
        self.preload_backgrounds()
        self.load_selected_background()
        # Pre-create every expensive display cache used by both the normal
        # 1280x720 window and the native fullscreen screen size. This keeps
        # fullscreen game changes from doing Pillow/ImageTk work on demand.
        self.preload_display_caches()

        self.canvas.bind("<Configure>", self.on_resize)
        self.canvas.bind("<Motion>", self.mouse_move)
        self.canvas.bind("<Button-1>", self.mouse_click)
        self.canvas.bind("<MouseWheel>", self.mouse_wheel)
        self.canvas.bind("<Button-4>", self.mouse_wheel)
        self.canvas.bind("<Button-5>", self.mouse_wheel)

        self.root.after(BACKGROUND_UPDATE_MS, self.animate_background)
        self.root.focus_force()
        try:
            self.canvas.focus_set()
        except tk.TclError:
            pass

    # ------------------------------------------------------------
    # INPUT
    # ------------------------------------------------------------

    def bind_events(self):
        bind_target = self.root.bind_all
        bind_target("<F11>", self.toggle_fullscreen)
        bind_target("<Escape>", self.close_launcher)
        bind_target("<Control-i>", self.import_controller_log)
        bind_target("<Control-I>", self.import_controller_log)
        bind_target("<Up>", lambda e: self._keyboard_action("up", self.move_selection, -1))
        bind_target("<Down>", lambda e: self._keyboard_action("down", self.move_selection, 1))
        bind_target("<Left>", lambda e: self._keyboard_action("left", self.cycle_filter, -1))
        bind_target("<Right>", lambda e: self._keyboard_action("right", self.cycle_filter, 1))
        bind_target("<Return>", lambda e: self._keyboard_action("launch", self.launch_selected))
        bind_target("<space>", lambda e: self._keyboard_action("launch", self.launch_selected))
        bind_target("<KeyPress-x>", lambda e: self._keyboard_action("launch", self.launch_selected))
        bind_target("<KeyPress-X>", lambda e: self._keyboard_action("launch", self.launch_selected))
        bind_target("<Tab>", lambda e: self._keyboard_action("sort", self.cycle_sort))
        bind_target("<KeyPress-h>", lambda e: self._keyboard_action("toggle_installed", self.toggle_hide_uninstalled))
        bind_target("<KeyPress-H>", lambda e: self._keyboard_action("toggle_installed", self.toggle_hide_uninstalled))
        bind_target("<Control-o>", self.open_game_folders)
        bind_target("<Control-O>", self.open_game_folders)
        bind_target("<F2>", self.open_game_folders)
        bind_target("<KeyPress-e>", lambda e: self._keyboard_action("choose_exe", self.choose_exe_for_current))
        bind_target("<KeyPress-E>", lambda e: self._keyboard_action("choose_exe", self.choose_exe_for_current))
        bind_target("<BackSpace>", lambda e: self._keyboard_action("up_folder", None))
        bind_target("<Delete>", lambda e: self._keyboard_action("delete", None))
        bind_target("<KeyPress-s>", lambda e: self._keyboard_action("scan", None) if self.page == "folders" else None)
        bind_target("<KeyPress-S>", lambda e: self._keyboard_action("scan", None) if self.page == "folders" else None)

        for number in range(1, 5):
            bind_target(
                str(number),
                lambda e, index=number - 1: self._keyboard_action("filter", self.set_filter, index),
            )

        # Start polling hardware controller input. This works in Steam Deck
        # Game Mode where Tkinter does not receive controller events.
        self._init_controller_input()
        self.root.after(30, self.poll_controller_input)

    def _normalize_controller_name(self, value):
        return re.sub(r"\s+", " ", str(value or "").strip()).lower()

    def _normalize_controller_mapping(self, mapping):
        if not isinstance(mapping, dict):
            return {}
        actions = mapping.get("actions") if isinstance(mapping.get("actions"), dict) else mapping
        result = {}
        for action, control in actions.items():
            action = str(action).strip().lower().replace(" ", "_").replace("-", "_")
            aliases = {
                "filter_previous": "filter_prev",
                "filter_next": "filter_next",
                "confirm": "launch",
                "confirm_launch": "launch",
                "sort_menu": "sort",
                "close_back": "close",
            }
            action = aliases.get(action, action)
            if action not in ("up", "down", "left", "right", "launch", "filter_prev", "filter_next", "sort", "close", "toggle_installed"):
                continue
            if isinstance(control, dict) and control.get("type"):
                item = dict(control)
                try:
                    if item.get("type") == "button":
                        item["index"] = int(item.get("index"))
                    elif item.get("type") == "hat":
                        item["index"] = int(item.get("index", 0))
                        pos = item.get("position", [0, 0])
                        item["position"] = [int(pos[0]), int(pos[1])]
                    elif item.get("type") == "axis":
                        item["index"] = int(item.get("index"))
                except (TypeError, ValueError, IndexError):
                    continue
                result[action] = item
        return result

    def _extract_controller_log(self, path):
        ext = os.path.splitext(path)[1].lower()
        if ext == ".json":
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            metadata = {}
            mappings = {}

            # Accept the logger's actual format: metadata lives under
            # "controller" and action results live under "tests".
            if isinstance(data, dict):
                controller = data.get("controller") if isinstance(data.get("controller"), dict) else data
                for key in ("name", "guid", "device_id", "instance_id"):
                    if key in controller:
                        metadata[key] = str(controller[key]).strip()

                raw = data.get("mappings") or data.get("mapping") or data.get("actions")
                if isinstance(raw, dict):
                    mappings.update(self._normalize_controller_mapping(raw))

                # Also accept generated mapping files containing
                # MGS_CONTROLLER_MAPPINGS.
                generated = data.get("MGS_CONTROLLER_MAPPINGS")
                if isinstance(generated, dict):
                    for key, value in generated.items():
                        if isinstance(value, dict):
                            metadata.setdefault("name", str(value.get("name", key)))
                            metadata.setdefault("guid", str(value.get("guid", "")))
                            mappings.update(self._normalize_controller_mapping(value))

                tests = data.get("tests")
                if isinstance(tests, list):
                    for test in tests:
                        if not isinstance(test, dict):
                            continue
                        action = str(test.get("action", "")).strip().lower().replace(" ", "_").replace("-", "_")
                        action = {"filter_previous": "filter_prev", "filter_next": "filter_next", "confirm": "launch", "sort_menu": "sort", "close_back": "close"}.get(action, action)
                        detected = test.get("detected")
                        if action not in ("up", "down", "left", "right", "launch", "filter_prev", "filter_next", "sort", "close", "toggle_installed") or not isinstance(detected, dict):
                            continue
                        event = str(detected.get("event", "")).upper()
                        if event in ("JOYBUTTONDOWN", "JOYBUTTONSTATE"):
                            button_value = detected.get("button", detected.get("index"))
                            if button_value is not None:
                                mappings[action] = {"type": "button", "index": int(button_value)}
                        elif event in ("JOYHATMOTION", "JOYHATSTATE"):
                            value = detected.get("value", detected.get("position", [0, 0]))
                            mappings[action] = {"type": "hat", "index": int(detected.get("hat", detected.get("index", 0))), "position": [int(value[0]), int(value[1])]}
                        elif event == "JOYAXISMOTION":
                            mappings[action] = {"type": "axis", "index": int(detected.get("axis", 0)), "value": float(detected.get("value", 0))}
            return metadata, mappings

        with open(path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
        metadata = {}
        mappings = {}
        current_action = None
        for line in lines:
            m = re.match(r"^\s*(name|controller name|guid|device[_ ]?id|instance[_ ]?id)\s*:\s*(.+?)\s*$", line, re.I)
            if m:
                key = m.group(1).lower().replace(" ", "_")
                if key == "controller_name": key = "name"
                metadata[key] = m.group(2).strip().strip("\"'")
                continue
            m = re.match(r"^\s*(?:REQUESTED|ACTION|TEST|INPUT)\s*:\s*(.+?)\s*$", line, re.I)
            if m:
                a = m.group(1).strip().lower()
                aliases = {"d-pad up":"up","d-pad down":"down","d-pad left":"left","d-pad right":"right","confirm / launch":"launch","confirm/launch":"launch","left shoulder / filter previous":"filter_prev","right shoulder / filter next":"filter_next","sort / menu":"sort","close / back":"close"}
                current_action = aliases.get(a, a.replace(" ", "_"))
                continue
            m = re.match(r"^\s*DETECTED\s*:\s*(.+?)\s*$", line, re.I)
            if m and current_action:
                raw = m.group(1)
                bm = re.search(r"button\s+(\d+)", raw, re.I)
                hm = re.search(r"hat\s+(\d+)\s*\((-?\d+)\s*,\s*(-?\d+)\)", raw, re.I)
                if bm:
                    mappings[current_action] = {"type":"button","index":int(bm.group(1))}
                elif hm:
                    mappings[current_action] = {"type":"hat","index":int(hm.group(1)),"position":[int(hm.group(2)),int(hm.group(3))]}
        return metadata, mappings

    def _load_imported_controller_mappings(self):
        # Prefer the writable database beside the EXE/script. If it does not
        # exist, fall back to a copy bundled into the EXE at build time.
        candidates = [self._controller_mapping_file]
        embedded = getattr(self, "_controller_embedded_mapping_file", "")
        if embedded and embedded not in candidates:
            candidates.append(embedded)
        self._imported_controller_mappings = {}
        for path in candidates:
            try:
                if not os.path.isfile(path):
                    continue
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self._imported_controller_mappings = data
                    return
            except Exception as error:
                print("Controller mapping database load error:", error)
        self._imported_controller_mappings = {}

    def _save_imported_controller_mapping(self, metadata, actions):
        guid = str(metadata.get("guid", "")).strip()
        name = str(metadata.get("name", "Unknown Controller")).strip()
        key = guid or ("name:" + self._normalize_controller_name(name))
        self._imported_controller_mappings[key] = {
            "name": name,
            "guid": guid,
            "actions": actions,
        }
        os.makedirs(os.path.dirname(self._controller_mapping_file), exist_ok=True)
        with open(self._controller_mapping_file, "w", encoding="utf-8") as f:
            json.dump(self._imported_controller_mappings, f, indent=4)
        return key

    def import_controller_log(self, event=None):
        path = filedialog.askopenfilename(
            title="IMPORT CONTROLLER LOG",
            filetypes=[
                ("Controller logs", "*.json *.txt"),
                ("JSON", "*.json"),
                ("Text", "*.txt"),
                ("All files", "*.*"),
            ],
        )
        if not path:
            return "break"
        try:
            metadata, actions = self._extract_controller_log(path)
            name = metadata.get("name", "Unknown Controller")
            guid = metadata.get("guid", "")
            if not guid:
                # GUID is useful but not mandatory. Name-only mappings are
                # deliberately supported so older logger files can still be used.
                print("Controller log has no GUID; importing by controller name.")
            if not actions:
                raise ValueError("No controller actions were found in the selected log.")
            self._save_imported_controller_mapping(metadata, actions)
            self._refresh_controller_identity(force=True)
            self.draw()
            messagebox.showinfo(
                "CONTROLLER IMPORTED",
                f"Controller: {name}\nGUID: {guid or 'Not recorded'}\n\nThe mapping has been saved and will be used when this controller is connected.",
            )
        except Exception as error:
            messagebox.showerror("CONTROLLER IMPORT FAILED", str(error))
        return "break"

    def _mapping_is_usable(self, mapping):
        if not mapping:
            return False
        controls = []
        for action, control in mapping.items():
            if not isinstance(control, dict):
                continue
            kind = control.get("type")
            if kind == "button":
                controls.append((kind, int(control.get("index", -1))))
            elif kind == "hat":
                pos = tuple(control.get("position", [0, 0]))
                controls.append((kind, int(control.get("index", 0)), pos))
        # A mapper log that records every test as the same hat direction is
        # not a usable controller mapping. Keep the profile for identification,
        # but fall back to the controller's built-in mapping for input.
        if len(controls) >= 4 and len(set(controls)) <= 2:
            return False
        return True

    def _builtin_controller_mapping(self, name):
        low = self._normalize_controller_name(name)
        if "xbox" in low:
            # Standard raw SDL/XInput-style Xbox layout used by the
            # controller trace: A=0, B=1, X=2, Y=3, LB=4, RB=5,
            # VIEW/BACK=6, MENU/START=7, LS=8, RS=9.
            return {
                "launch": {"type":"button","index":0},
                "filter_prev": {"type":"button","index":4},
                "filter_next": {"type":"button","index":5},
                "close": {"type":"button","index":6},
                "sort": {"type":"button","index":7},
                "toggle_installed": {"type":"button","index":3},
                "up": {"type":"hat","index":0,"position":[0,1]},
                "down": {"type":"hat","index":0,"position":[0,-1]},
                "left": {"type":"hat","index":0,"position":[-1,0]},
                "right": {"type":"hat","index":0,"position":[1,0]},
            }
        if "dualsense" in low or "wireless controller" in low or "dualshock" in low or "ps5" in low or "ps4" in low:
            return {
                "launch": {"type":"button","index":0},
                "close": {"type":"button","index":4},
                "sort": {"type":"button","index":6},
                "toggle_installed": {"type":"button","index":3},
                "filter_prev": {"type":"button","index":9},
                "filter_next": {"type":"button","index":10},
                "up": {"type":"button","index":11},
                "down": {"type":"button","index":12},
                "left": {"type":"button","index":13},
                "right": {"type":"button","index":14},
            }
        if "switch pro" in low or "nintendo switch" in low:
            return {
                "launch": {"type":"button","index":2},
                "close": {"type":"button","index":4},
                "sort": {"type":"button","index":6},
                "filter_prev": {"type":"button","index":9},
                "filter_next": {"type":"button","index":10},
                "up": {"type":"button","index":11},
                "down": {"type":"button","index":12},
                "left": {"type":"button","index":13},
                "right": {"type":"button","index":14},
            }
        return {}

    def _runtime_controller_mapping(self):
        if self._mapping_is_usable(self.controller_mapping):
            return self.controller_mapping
        return self._builtin_controller_mapping(self.controller_name)

    def _find_imported_mapping(self, name, guid):
        guid = str(guid or "").strip()
        if guid and guid in self._imported_controller_mappings:
            return self._imported_controller_mappings[guid]
        wanted = self._normalize_controller_name(name)
        for value in self._imported_controller_mappings.values():
            if isinstance(value, dict) and self._normalize_controller_name(value.get("name")) == wanted:
                return value
        return None

    def _set_controller_identity(self, connected, name="NO CONTROLLER", guid="", source="NONE"):
        old = (self.controller_connected, self.controller_name, self.controller_guid, self.controller_imported)
        self.controller_connected = bool(connected)
        self.controller_name = str(name or "NO CONTROLLER")
        self.controller_guid = str(guid or "")
        self.controller_source = str(source or "NONE")
        mapping = self._find_imported_mapping(self.controller_name, self.controller_guid) if connected else None
        self.controller_mapping = self._normalize_controller_mapping(mapping or {})
        self.controller_imported = bool(mapping)
        new = (self.controller_connected, self.controller_name, self.controller_guid, self.controller_imported)
        if old != new:
            self.request_draw()

    def _rescan_linux_input_devices(self):
        if os.name != "posix":
            return
        known_event = {path for path, _fd in self._linux_input_devices}
        for path in sorted(glob.glob("/dev/input/event*")):
            if path in known_event:
                continue
            try:
                fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
                self._linux_input_devices.append((path, fd))
            except OSError:
                pass

        current_event = set(glob.glob("/dev/input/event*"))
        kept = []
        for path, fd in self._linux_input_devices:
            if path in current_event:
                kept.append((path, fd))
            else:
                try:
                    os.close(fd)
                except OSError:
                    pass
        self._linux_input_devices = kept

        known_js = {path for path, _fd in self._linux_js_devices}
        for path in sorted(glob.glob("/dev/input/js*")):
            if path in known_js:
                continue
            try:
                fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
                self._linux_js_devices.append((path, fd))
                self._linux_js_buttons[path] = {}
                self._linux_js_axes[path] = {}
            except OSError:
                pass

        current_js = set(glob.glob("/dev/input/js*"))
        kept_js = []
        for path, fd in self._linux_js_devices:
            if path in current_js:
                kept_js.append((path, fd))
            else:
                try:
                    os.close(fd)
                except OSError:
                    pass
                self._linux_js_buttons.pop(path, None)
                self._linux_js_axes.pop(path, None)
        self._linux_js_devices = kept_js

    def _refresh_controller_identity(self, force=False):
        """Refresh identity without repeatedly opening/rebinding Windows HID devices.

        Windows hot-plug is handled by the SDL event path.  The old implementation
        queried joystick 0 and re-initialised it during swaps, which could block the
        Tk event loop while Windows was still tearing down the previous HID device.
        """
        now = time.monotonic()
        if not force and now - self._controller_last_scan < 1.0:
            return
        self._controller_last_scan = now

        if os.name == "nt":
            # Do not probe the physical joystick here.  _poll_windows_pygame_events
            # owns Windows SDL hot-plug state.
            if self._windows_pygame_ready and self._windows_pygame_joystick is not None:
                return
            if force and not self._windows_pygame_ready:
                self._init_windows_pygame_controller()
            return

        self._rescan_linux_input_devices()
        found = None
        if pygame is not None:
            try:
                if not pygame.get_init():
                    pygame.init()
                pygame.joystick.init()
                count = pygame.joystick.get_count()
                if count > 0:
                    js = pygame.joystick.Joystick(0)
                    if not js.get_init():
                        js.init()
                    name = js.get_name() or "UNKNOWN CONTROLLER"
                    guid = ""
                    try:
                        guid = js.get_guid()
                    except Exception:
                        pass
                    found = (name, guid, "SDL / PYGAME")
            except Exception:
                found = None

        if found is None:
            paths = sorted(glob.glob("/dev/input/js*")) if os.name == "posix" else []
            if paths:
                found = ("LINUX CONTROLLER", "", "LINUX JOYSTICK")

        if found is None:
            self._set_controller_identity(False)
            self._controller_hotplug_signature = None
            return

        name, guid, source = found
        signature = (name, guid, source)
        if force or signature != self._controller_hotplug_signature:
            self._controller_hotplug_signature = signature
            self._set_controller_identity(True, name, guid, source)

    def _controller_status_text(self):
        if not self.controller_connected:
            return "CONTROLLER: NOT CONNECTED"
        if self.controller_imported and self._mapping_is_usable(self.controller_mapping):
            suffix = " | IMPORTED MAPPING"
        elif self.controller_imported:
            suffix = " | IMPORTED PROFILE / BUILT-IN INPUT"
        else:
            suffix = " | BUILT-IN MAPPING"
        return f"CONTROLLER: {self.controller_name}{suffix}"

    def close_launcher(self, event=None):
        """Close the launcher completely when ESC is pressed."""
        if event is not None and self.page == "folders":
            # ESC on the Game Folders page goes back one step.
            self._fp_back()
            return "break"
        self.close_input_devices()
        self.root.destroy()

    def _keyboard_action(self, action, callback, *args):
        self.input_mode = "KEYBOARD"
        self.last_input_time = time.monotonic()
        if self.page == "folders":
            page_actions = {"sort": "switch", "toggle_installed": None, "filter": None, "choose_exe": None}
            action = page_actions.get(action, action)
            if action:
                self._fp_input(action)
            return
        if action in ("back", "delete", "up_folder"):
            return
        callback(*args)

    def _init_controller_input(self):
        # Windows: use XInput only.  Do not touch Linux input APIs here.
        if os.name == "nt":
            self._windows_xinput = None
            for dll_name in ("xinput1_4.dll", "xinput1_3.dll", "xinput9_1_0.dll"):
                try:
                    dll = ctypes.WinDLL(dll_name)
                    get_state = dll.XInputGetState
                    get_state.argtypes = [ctypes.c_uint, ctypes.c_void_p]
                    get_state.restype = ctypes.c_uint
                    self._windows_xinput = get_state
                    break
                except (OSError, AttributeError):
                    continue
                except Exception:
                    continue

            # All SDL controller discovery, input and hot-plug handling now
            # lives in a worker thread. Tkinter never calls SDL/Windows HID
            # functions directly, so a controller swap cannot freeze the UI.
            self._start_controller_worker()
            return

        if os.name == "posix":
            # Steam Deck Game Mode can expose the controller as a Linux joystick
            # (/dev/input/js*) rather than an event device.  Poll both interfaces
            # so this works with Steam Input as well as a directly exposed pad.
            for path in sorted(glob.glob("/dev/input/event*")):
                try:
                    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
                    self._linux_input_devices.append((path, fd))
                except OSError:
                    continue
            for path in sorted(glob.glob("/dev/input/js*")):
                try:
                    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
                    self._linux_js_devices.append((path, fd))
                    self._linux_js_buttons[path] = {}
                    self._linux_js_axes[path] = {}
                except OSError:
                    continue

    def _start_controller_worker(self):
        if self._controller_worker_started:
            return
        self._controller_worker_started = True
        self._controller_worker_stop.clear()
        self._controller_worker_thread = threading.Thread(
            target=self._controller_worker_main,
            name="MGS-Controller",
            daemon=True,
        )
        self._controller_worker_thread.start()

    def _controller_worker_main(self):
        """Own the entire Windows SDL joystick lifecycle off the Tk thread."""
        if pygame is None:
            self._controller_worker_queue.put(("error", "pygame unavailable"))
            return

        joystick = None
        instance_id = None
        axis_state = {0: 0, 1: 0}

        try:
            pygame.init()
            pygame.joystick.init()
            pygame.event.set_allowed(None)
            for event_type in (
                getattr(pygame, "JOYBUTTONDOWN", None),
                getattr(pygame, "JOYHATMOTION", None),
                getattr(pygame, "JOYAXISMOTION", None),
                getattr(pygame, "JOYDEVICEADDED", None),
                getattr(pygame, "JOYDEVICEREMOVED", None),
            ):
                if event_type is not None:
                    pygame.event.set_allowed(event_type)

            while not self._controller_worker_stop.is_set():
                try:
                    pygame.event.pump()
                    events = pygame.event.get()
                except Exception as exc:
                    self._controller_worker_queue.put(("error", str(exc)))
                    time.sleep(0.20)
                    continue

                for event in events:
                    event_type = getattr(event, "type", None)

                    if event_type == getattr(pygame, "JOYDEVICEREMOVED", -9999):
                        removed = getattr(event, "instance_id", None)
                        if instance_id is None or removed == instance_id:
                            # Do not quit a stale HID handle during removal.
                            # Some Windows drivers block while the device is
                            # physically disappearing; the worker can simply
                            # drop the reference and wait for JOYDEVICEADDED.
                            joystick = None
                            instance_id = None
                            axis_state = {0: 0, 1: 0}
                            self._controller_worker_queue.put(("disconnected",))
                        continue

                    if event_type == getattr(pygame, "JOYDEVICEADDED", -9998):
                        # Open the newly reported device on the worker only.
                        if joystick is None:
                            try:
                                index = int(getattr(event, "device_index", 0))
                                joystick = pygame.joystick.Joystick(index)
                                joystick.init()
                                instance_id = joystick.get_instance_id()
                                name = joystick.get_name() or "UNKNOWN CONTROLLER"
                                try:
                                    guid = joystick.get_guid()
                                except Exception:
                                    guid = ""
                                self._controller_worker_queue.put(("connected", name, guid))
                            except Exception as exc:
                                joystick = None
                                instance_id = None
                                self._controller_worker_queue.put(("error", f"device add: {exc}"))
                        continue

                    if joystick is None:
                        continue

                    event_instance = getattr(event, "instance_id", getattr(event, "joy", None))
                    if instance_id is not None and event_instance is not None and event_instance != instance_id:
                        continue

                    if event_type == getattr(pygame, "JOYBUTTONDOWN", -1000):
                        self._controller_worker_queue.put((
                            "button", int(getattr(event, "button", -1))
                        ))
                    elif event_type == getattr(pygame, "JOYHATMOTION", -1001):
                        self._controller_worker_queue.put((
                            "hat",
                            int(getattr(event, "hat", 0)),
                            tuple(getattr(event, "value", (0, 0))),
                        ))
                    elif event_type == getattr(pygame, "JOYAXISMOTION", -1002):
                        # Debounce axes in the worker. Raw stick events can
                        # arrive hundreds of times during reconnect/noise.
                        axis = int(getattr(event, "axis", -1))
                        value = float(getattr(event, "value", 0.0))
                        if axis in (0, 1):
                            deadzone = 0.35
                            direction = 0
                            if value < -deadzone:
                                direction = -1
                            elif value > deadzone:
                                direction = 1
                            if axis_state.get(axis, 0) != direction:
                                axis_state[axis] = direction
                                self._controller_worker_queue.put(("axis", axis, value))

                # Do not repeatedly enumerate joystick devices here.
                # Windows can spend a long time enumerating a HID device while
                # it is being unplugged/reconnected. SDL's JOYDEVICEADDED event
                # is the only reconnect trigger.

                time.sleep(0.010)

        except Exception as exc:
            self._controller_worker_queue.put(("error", f"worker: {exc}"))
        finally:
            try:
                if joystick is not None:
                    joystick.quit()
            except Exception:
                pass
            try:
                pygame.joystick.quit()
            except Exception:
                pass
            try:
                pygame.quit()
            except Exception:
                pass

    def _drain_controller_worker_queue(self):
        """Apply only cheap controller events on Tkinter's main thread."""
        changed = False
        try:
            processed = 0
            max_events = 40
            while processed < max_events:
                try:
                    item = self._controller_worker_queue.get_nowait()
                except queue.Empty:
                    break
                processed += 1
                kind = item[0]

                if kind == "connected":
                    _, name, guid = item
                    self._set_controller_identity(True, name, guid, "SDL / PYGAME WORKER")
                    changed = True
                    continue

                if kind == "disconnected":
                    self._set_controller_identity(False)
                    self._controller_hotplug_signature = None
                    changed = True
                    continue

                if kind == "error":
                    # Diagnostics only; never let a controller error interrupt Tk.
                    self._trace_controller(f"WORKER: {item[1]}")
                    continue

                if kind == "button":
                    button = item[1]
                    mapping = self._runtime_controller_mapping()
                    for action, spec in mapping.items():
                        if isinstance(spec, dict) and spec.get("type") == "button":
                            try:
                                if int(spec.get("index", -1)) == button:
                                    self._emit_controller_action(action)
                                    break
                            except (TypeError, ValueError):
                                pass
                    continue

                if kind == "hat":
                    _, hat_index, hat_value = item
                    mapping = self._runtime_controller_mapping()
                    for action, spec in mapping.items():
                        if isinstance(spec, dict) and spec.get("type") == "hat":
                            try:
                                if int(spec.get("index", 0)) == hat_index:
                                    expected = spec.get("position", spec.get("value", ()))
                                    if tuple(expected) == tuple(hat_value):
                                        self._emit_controller_action(action)
                                        break
                            except (TypeError, ValueError):
                                pass
                    continue

                if kind == "axis":
                    _, axis, value = item
                    if axis in (0, 1):
                        deadzone = 0.35
                        active = None
                        if axis == 0 and abs(value) > deadzone:
                            active = "left" if value < 0 else "right"
                        elif axis == 1 and abs(value) > deadzone:
                            active = "up" if value < 0 else "down"
                        for action in self._windows_pygame_axes:
                            if active == action:
                                if not self._windows_pygame_axes[action]:
                                    self._emit_controller_action(action)
                                self._windows_pygame_axes[action] = True
                            elif action in ("up", "down", "left", "right"):
                                self._windows_pygame_axes[action] = False
                    continue
        except queue.Empty:
            pass

        if changed:
            self.request_draw()

    def _init_windows_sdl_gamecontroller(self):
        """Initialise SDL's standardized GameController mapping on Windows."""
        api = pygame_controller_api
        if api is None or pygame is None:
            return False
        try:
            if not pygame.get_init():
                pygame.init()
            api.init()
            count = api.get_count()
            if count <= 0:
                return False

            for index in range(count):
                try:
                    if not api.is_controller(index):
                        continue
                    controller = api.Controller(index)
                    controller.init()
                    try:
                        self._trace_controller(
                            f"SDL GAMECONTROLLER CONNECTED index={index} "
                            f"name={controller.get_name()!r}"
                        )
                    except Exception:
                        pass
                    self._windows_sdl_controller = controller
                    self._windows_sdl_controller_ready = True

                    # Seed the current state so startup-held controls do not
                    # immediately trigger a launcher action.
                    button_names = (
                        "A", "START", "LEFTSHOULDER", "RIGHTSHOULDER",
                        "DPAD_UP", "DPAD_DOWN", "DPAD_LEFT", "DPAD_RIGHT",
                    )
                    self._windows_sdl_button_state = {}
                    for name in button_names:
                        button = getattr(api.Button, name, None)
                        if button is not None:
                            self._windows_sdl_button_state[name] = bool(controller.get_button(button))

                    for action in self._windows_sdl_axis_state:
                        self._windows_sdl_axis_state[action] = False

                    return True
                except Exception:
                    continue
        except Exception as error:
            print("Windows SDL GameController init error:", error)

        self._windows_sdl_controller = None
        self._windows_sdl_controller_ready = False
        return False

    def _trace_controller(self, message):
        """Write Windows controller diagnostics to controller_trace.txt."""
        try:
            trace_path = os.path.join(BASE_DIR, "controller_trace.txt")
            stamp = time.strftime("%Y-%m-%d %H:%M:%S")
            line = f"[{stamp}] {message}\n"
            with open(trace_path, "a", encoding="utf-8") as trace_file:
                trace_file.write(line)
            print(line, end="")
        except Exception:
            pass

    def _poll_windows_sdl_gamecontroller(self):
        """Poll SDL's standardized controller layout for standalone Windows."""
        api = pygame_controller_api
        controller = self._windows_sdl_controller
        if not self._windows_sdl_controller_ready or api is None or controller is None or pygame is None:
            return

        try:
            pygame.event.pump()

            # TRACE: standardized SDL button transitions.
            trace_buttons = (
                "A", "B", "X", "Y", "BACK", "START",
                "LEFTSTICK", "RIGHTSTICK", "LEFTSHOULDER",
                "RIGHTSHOULDER", "DPAD_UP", "DPAD_DOWN",
                "DPAD_LEFT", "DPAD_RIGHT",
            )
            for trace_name in trace_buttons:
                trace_button = getattr(api.Button, trace_name, None)
                if trace_button is None:
                    continue
                trace_pressed = bool(controller.get_button(trace_button))
                trace_key = f"TRACE_{trace_name}"
                trace_previous = self._windows_sdl_button_state.get(trace_key, False)
                if trace_pressed != trace_previous:
                    self._trace_controller(
                        f"SDL GAMECONTROLLER BUTTON {trace_name} = {int(trace_pressed)}"
                    )
                self._windows_sdl_button_state[trace_key] = trace_pressed

            button_actions = {
                "A": "launch",
                "START": "sort",
                "LEFTSHOULDER": "filter_prev",
                "RIGHTSHOULDER": "filter_next",
                "DPAD_UP": "up",
                "DPAD_DOWN": "down",
                "DPAD_LEFT": "left",
                "DPAD_RIGHT": "right",
            }

            # Read the standardized D-pad as one directional control.
            # Some Windows HID drivers can briefly report two D-pad directions
            # at once; emitting both would make SELECT also change FILTER.
            dpad_states = {}
            for name in ("DPAD_UP", "DPAD_DOWN", "DPAD_LEFT", "DPAD_RIGHT"):
                button = getattr(api.Button, name, None)
                if button is not None:
                    dpad_states[name] = bool(controller.get_button(button))

            dpad_direction = None
            for name, action in ((
                ("DPAD_UP", "up"),
                ("DPAD_DOWN", "down"),
                ("DPAD_LEFT", "left"),
                ("DPAD_RIGHT", "right"),
            )):
                pressed = dpad_states.get(name, False)
                previous = self._windows_sdl_button_state.get(name, False)
                if pressed and dpad_direction is None:
                    dpad_direction = (name, action, previous)
                self._windows_sdl_button_state[name] = pressed

            if dpad_direction is not None:
                _name, action, previous = dpad_direction
                if not previous:
                    self._emit_controller_action(action)

            # Face/shoulder/start buttons remain independent of navigation.
            for name, action in ((
                ("A", "launch"),
                ("Y", "toggle_installed"),
                ("START", "sort"),
                ("LEFTSHOULDER", "filter_prev"),
                ("RIGHTSHOULDER", "filter_next"),
            )):
                button = getattr(api.Button, name, None)
                if button is None:
                    continue
                pressed = bool(controller.get_button(button))
                previous = self._windows_sdl_button_state.get(name, False)
                if pressed and not previous:
                    self._emit_controller_action(action)
                self._windows_sdl_button_state[name] = pressed

            # Only read the left stick when the D-pad is neutral. This prevents
            # a second directional action in the same polling cycle.
            if dpad_states and any(dpad_states.values()):
                for action in self._windows_sdl_axis_state:
                    self._windows_sdl_axis_state[action] = False
                return

            axis_x = getattr(api.Axis, "LEFTX", None)
            axis_y = getattr(api.Axis, "LEFTY", None)
            if axis_x is None or axis_y is None:
                return

            raw_x = int(controller.get_axis(axis_x))
            raw_y = int(controller.get_axis(axis_y))
            threshold = 10000
            # Treat the stick as a single 4-way control.  A real stick often
            # has a small amount of movement on both axes; choosing by fixed
            # button order can turn UP/DOWN into RIGHT/LEFT as well.
            # The dominant axis decides the direction.
            active_action = None
            if abs(raw_x) > threshold or abs(raw_y) > threshold:
                if abs(raw_y) >= abs(raw_x):
                    active_action = "up" if raw_y < -threshold else "down" if raw_y > threshold else None
                else:
                    active_action = "left" if raw_x < -threshold else "right" if raw_x > threshold else None

            for action in self._windows_sdl_axis_state:
                active = (action == active_action)
                previous = self._windows_sdl_axis_state[action]
                if active and not previous:
                    self._emit_controller_action(action)
                self._windows_sdl_axis_state[action] = active
        except Exception as error:
            print("Windows SDL GameController polling error:", error)

    def _init_windows_pygame_controller(self):
        if pygame is None:
            self._trace_controller("RAW SDL UNAVAILABLE: pygame import failed (possible frozen-build dependency omission)")
            return
        try:
            if not pygame.get_init():
                pygame.init()
            # Explicitly initialise the joystick/event subsystems.  This is
            # deliberately done here as well as the top-level pygame init so
            # frozen Windows builds cannot depend on pygame's lazy subsystem
            # loading.
            pygame.joystick.init()
            pygame.event.pump()
            count = pygame.joystick.get_count()
            self._trace_controller(
                f"PYGAME RUNTIME frozen={PYGAME_FROZEN} version={getattr(pygame, '__version__', '?')} joystick_count={count}"
            )
            if count <= 0:
                return

            # Use the first physical controller SDL exposes.  Initialise its
            # current state without generating an action, so a held stick or
            # button at startup cannot cause phantom input.
            for index in range(count):
                joystick = pygame.joystick.Joystick(index)
                joystick.init()
                self._windows_pygame_joystick = joystick
                try:
                    self._windows_pygame_instance_id = joystick.get_instance_id()
                except Exception:
                    self._windows_pygame_instance_id = None
                self._windows_pygame_ready = True
                try:
                    self._set_controller_identity(True, joystick.get_name(), joystick.get_guid(), "SDL / PYGAME")
                except Exception:
                    self._set_controller_identity(True, joystick.get_name(), "", "SDL / PYGAME")
                pygame.event.pump()
                try:
                    self._trace_controller(
                        f"RAW SDL CONNECTED name={joystick.get_name()!r} "
                        f"buttons={joystick.get_numbuttons()} "
                        f"axes={joystick.get_numaxes()} "
                        f"hats={joystick.get_numhats()}"
                    )
                except Exception:
                    pass

                # Calibrate the physical controller's neutral state.  Some
                # standalone Windows DirectInput pads report a non-zero
                # resting stick value; treating that raw value as absolute
                # input causes permanent RIGHT/LEFT movement.
                if joystick.get_numaxes() >= 2:
                    self._windows_pygame_axis_center = (
                        joystick.get_axis(0),
                        joystick.get_axis(1),
                    )
                else:
                    self._windows_pygame_axis_center = (0.0, 0.0)

                self._windows_pygame_hat = (
                    joystick.get_hat(0) if joystick.get_numhats() else (0, 0)
                )

                # Seed button states from the controller's current state so
                # a button held while the launcher starts is not interpreted
                # as a new press (which can cause an immediate game launch).
                self._windows_pygame_button_state = {}
                for button in (0, 6, 9, 10, 11, 12, 13, 14):
                    if button < joystick.get_numbuttons():
                        self._windows_pygame_button_state[button] = bool(
                            joystick.get_button(button)
                        )

                for action in self._windows_pygame_axes:
                    self._windows_pygame_axes[action] = False
                self._windows_pygame_started = True
                return
        except Exception as error:
            print("Windows SDL controller init error:", error)
            self._windows_pygame_joystick = None
            self._windows_pygame_ready = False

    def _poll_windows_pygame_controller(self):
        """Process SDL joystick events with minimal per-frame device queries.

        This avoids repeatedly asking Windows for every HID button and avoids
        reopening a device during a hot-swap.  SDL's event queue is specifically
        intended to keep input state synchronised.
        """
        if pygame is None:
            return

        try:
            pygame.event.pump()
            events = pygame.event.get()

            joystick = self._windows_pygame_joystick
            instance_id = self._windows_pygame_instance_id

            for event in events:
                event_type = getattr(event, "type", None)

                # SDL 2 hot-plug events.
                if event_type == getattr(pygame, "JOYDEVICEREMOVED", -9999):
                    removed = getattr(event, "instance_id", None)
                    if instance_id is None or removed == instance_id:
                        self._trace_controller(f"SDL DEVICE REMOVED instance={removed}")
                        try:
                            if joystick is not None:
                                joystick.quit()
                        except Exception:
                            pass
                        self._windows_pygame_joystick = None
                        self._windows_pygame_ready = False
                        self._windows_pygame_instance_id = None
                        self._windows_pygame_button_state.clear()
                        self._set_controller_identity(False)
                        for action in self._windows_pygame_axes:
                            self._windows_pygame_axes[action] = False
                        # Do not re-open the device in the same event burst.
                        self.root.after(50, self._reconnect_windows_controller)
                    continue

                if event_type == getattr(pygame, "JOYDEVICEADDED", -9998):
                    self._trace_controller(f"SDL DEVICE ADDED device_index={getattr(event, 'device_index', '?')}")
                    if not self._windows_pygame_ready:
                        self.root.after(50, self._reconnect_windows_controller)
                    continue

                # Ignore events from an old controller after a swap.
                event_instance = getattr(event, "instance_id", getattr(event, "joy", None))
                if instance_id is not None and event_instance is not None and event_instance != instance_id:
                    continue

                if event_type == getattr(pygame, "JOYBUTTONDOWN", -1000):
                    button = int(getattr(event, "button", -1))
                    mapping = self._runtime_controller_mapping()
                    for action, spec in mapping.items():
                        if isinstance(spec, dict) and spec.get("type") == "button" and int(spec.get("index", -1)) == button:
                            self._emit_controller_action(action)
                            break
                    continue

                if event_type == getattr(pygame, "JOYHATMOTION", -1001):
                    hat = tuple(getattr(event, "value", (0, 0)))
                    mapping = self._runtime_controller_mapping()
                    for action, spec in mapping.items():
                        if isinstance(spec, dict) and spec.get("type") == "hat" and int(spec.get("index", 0)) == int(getattr(event, "hat", 0)):
                            expected = spec.get("position", spec.get("value", ()))
                            if tuple(expected) == tuple(hat):
                                self._emit_controller_action(action)
                                break
                    continue

                if event_type == getattr(pygame, "JOYAXISMOTION", -1002):
                    axis = int(getattr(event, "axis", -1))
                    value = float(getattr(event, "value", 0.0))
                    if axis in (0, 1):
                        deadzone = 0.35
                        active = None
                        if axis == 0 and abs(value) > deadzone:
                            active = "left" if value < 0 else "right"
                        elif axis == 1 and abs(value) > deadzone:
                            active = "up" if value < 0 else "down"
                        for action in self._windows_pygame_axes:
                            if active == action:
                                if not self._windows_pygame_axes[action]:
                                    self._emit_controller_action(action)
                                self._windows_pygame_axes[action] = True
                            elif action in ("up", "down", "left", "right"):
                                self._windows_pygame_axes[action] = False
                    continue

            # If SDL says the device disappeared without delivering a hot-plug event,
            # perform one cheap count check.  Do not repeatedly open joystick 0.
            if self._windows_pygame_ready and self._windows_pygame_joystick is not None:
                try:
                    if pygame.joystick.get_count() <= 0:
                        self._windows_pygame_joystick = None
                        self._windows_pygame_ready = False
                        self._windows_pygame_instance_id = None
                        self._set_controller_identity(False)
                        self.root.after(50, self._reconnect_windows_controller)
                except Exception:
                    pass

        except Exception as error:
            self._trace_controller(f"SDL EVENT POLL ERROR: {error}")

    def _reconnect_windows_controller(self):
        # Reconnection is owned by the controller worker. Kept as a no-op for
        # compatibility with older scheduled callbacks in this source.
        return

    def _mark_controller(self):
        self.input_mode = "CONTROLLER"
        self.last_input_time = time.monotonic()

    def _controller_action(self, action):
        if self.page == "folders":
            page_actions = {
                "up": "up", "down": "down", "left": "left", "right": "right",
                "launch": "launch", "close": "back", "filter_prev": "up_folder",
                "filter_next": "switch", "sort": "scan",
            }
            if action in page_actions:
                self._fp_input(page_actions[action])
            return
        if action == "up":
            self.move_selection(-1)
        elif action == "down":
            self.move_selection(1)
        elif action in ("left", "filter_prev"):
            self.cycle_filter(-1)
        elif action == "right":
            self.cycle_filter(1)
        elif action == "launch":
            self.launch_selected()
        elif action == "sort":
            self.cycle_sort()
        elif action == "filter_next":
            self.cycle_filter(1)
        elif action == "close":
            self.close_launcher()
        elif action == "toggle_installed":
            self.toggle_hide_uninstalled()

    def _emit_controller_action(self, action):
        self._mark_controller()
        self._controller_action(action)

    def _poll_linux_controller(self):
        event_struct = struct.Struct("llHHi")
        key_codes = {304, 305, 307, 308, 310, 311, 314, 315, 544, 545, 546, 547}
        for path, fd in list(self._linux_input_devices):
            try:
                data = os.read(fd, event_struct.size * 32)
            except BlockingIOError:
                continue
            except OSError:
                continue
            for offset in range(0, len(data) - event_struct.size + 1, event_struct.size):
                _sec, _usec, event_type, code, value = event_struct.unpack_from(data, offset)
                if event_type == 1 and code in key_codes:
                    if value == 1:
                        if code == 544:
                            self._emit_controller_action("up")
                        elif code == 545:
                            self._emit_controller_action("down")
                        elif code == 546:
                            self._emit_controller_action("left")
                        elif code == 547:
                            self._emit_controller_action("right")
                        elif code in (304, 308):
                            self._emit_controller_action("launch")
                        elif code in (310, 311):
                            self._emit_controller_action("filter_next")
                        elif code == 315:
                            self._emit_controller_action("sort")
                        elif code == 307:
                            self._emit_controller_action("toggle_installed")
                elif event_type == 3 and code in (0, 1, 16, 17):
                    threshold = 12000
                    # 0/1 are the left stick axes. 16/17 are the common
                    # Linux ABS_HAT0X/ABS_HAT0Y D-pad axes.
                    if code in (0, 16):
                        negative_name, positive_name = "left", "right"
                        negative = value < -threshold if code == 0 else value < 0
                        positive = value > threshold if code == 0 else value > 0
                    else:
                        negative_name, positive_name = "up", "down"
                        negative = value < -threshold if code == 1 else value < 0
                        positive = value > threshold if code == 1 else value > 0

                    if negative and not self._controller_axis_state[negative_name]:
                        self._controller_axis_state[negative_name] = True
                        self._emit_controller_action(negative_name)
                    elif not negative:
                        self._controller_axis_state[negative_name] = False

                    if positive and not self._controller_axis_state[positive_name]:
                        self._controller_axis_state[positive_name] = True
                        self._emit_controller_action(positive_name)
                    elif not positive:
                        self._controller_axis_state[positive_name] = False

    def _poll_linux_joystick(self):
        # Linux joystick API: uint32 time, int16 value, uint8 type, uint8 number.
        # This path is particularly useful in Steam Deck Game Mode, where the
        # controller may not be readable through Tkinter's normal key events.
        event_struct = struct.Struct("IhBB")
        for path, fd in list(self._linux_js_devices):
            try:
                data = os.read(fd, event_struct.size * 64)
            except BlockingIOError:
                continue
            except OSError:
                continue

            buttons = self._linux_js_buttons.setdefault(path, {})
            axes = self._linux_js_axes.setdefault(path, {})
            for offset in range(0, len(data) - event_struct.size + 1, event_struct.size):
                _timestamp, value, event_type, number = event_struct.unpack_from(data, offset)
                event_type &= 0x7F  # remove JS_EVENT_INIT flag

                if event_type == 1:  # button
                    pressed = value != 0
                    previous = buttons.get(number, False)
                    buttons[number] = pressed
                    if pressed and not previous:
                        runtime_mapping = self._runtime_controller_mapping()
                        matched = False
                        for action, control in runtime_mapping.items():
                            if control.get("type") == "button" and int(control.get("index", -1)) == number:
                                self._emit_controller_action(action)
                                matched = True
                                break
                        if not matched:
                            # Standard Linux/SDL joystick button order used by the
                            # Steam Deck controller.
                            if number == 0:
                                self._emit_controller_action("launch")
                            elif number in (4, 5):
                                self._emit_controller_action("filter_next")
                            elif number == 7:
                                self._emit_controller_action("sort")
                            elif number == 3:
                                self._emit_controller_action("toggle_installed")
                            elif number in (11, 13):
                                self._emit_controller_action("up" if number == 11 else "down")
                            elif number in (14, 12):
                                self._emit_controller_action("left" if number == 14 else "right")

                elif event_type == 2:  # axis
                    axes[number] = value
                    threshold = 16000
                    # Stick axes. D-pad axes (when exposed as 6/7) are also
                    # accepted below.
                    if number in (0, 6):
                        negative = value < -threshold
                        positive = value > threshold
                        for action, active in (("left", negative), ("right", positive)):
                            if active and not self._controller_axis_state[action]:
                                self._controller_axis_state[action] = True
                                self._emit_controller_action(action)
                            elif not active:
                                self._controller_axis_state[action] = False
                    elif number in (1, 7):
                        negative = value < -threshold
                        positive = value > threshold
                        for action, active in (("up", negative), ("down", positive)):
                            if active and not self._controller_axis_state[action]:
                                self._controller_axis_state[action] = True
                                self._emit_controller_action(action)
                            elif not active:
                                self._controller_axis_state[action] = False

    def _poll_windows_controller(self):
        # Windows controller input: poll all four XInput slots.
        # This also handles controllers that Windows assigns to a slot other
        # than controller 0 (common with Steam Input / multiple HID devices).
        get_state = self._windows_xinput
        if get_state is None:
            return

        class XInputGamepad(ctypes.Structure):
            _fields_ = [
                ("wButtons", ctypes.c_ushort),
                ("bLeftTrigger", ctypes.c_ubyte),
                ("bRightTrigger", ctypes.c_ubyte),
                ("sThumbLX", ctypes.c_short),
                ("sThumbLY", ctypes.c_short),
                ("sThumbRX", ctypes.c_short),
                ("sThumbRY", ctypes.c_short),
            ]

        class XInputState(ctypes.Structure):
            _fields_ = [
                ("dwPacketNumber", ctypes.c_uint),
                ("Gamepad", XInputGamepad),
            ]

        connected = False

        for user_index in range(4):
            state = XInputState()
            try:
                result = get_state(user_index, ctypes.byref(state))
            except (OSError, ctypes.ArgumentError):
                continue
            except Exception as error:
                print("Windows controller error:", error)
                continue

            if result != 0:
                self._last_controller_buttons[user_index] = 0
                continue

            connected = True
            buttons = state.Gamepad.wButtons
            previous = self._last_controller_buttons[user_index]
            newly_pressed = buttons & ~previous

            mapping = (
                (0x0001, "up"),       # D-pad up
                (0x0002, "down"),     # D-pad down
                (0x0004, "left"),     # D-pad left
                (0x0008, "right"),    # D-pad right
                (0x1000, "launch"),   # A
                (0x8000, "toggle_installed"),  # Y
                (0x0010, "sort"),     # Start
                (0x0100, "filter_next"),  # LB
                (0x0200, "filter_next"),  # RB
            )

            for mask, action in mapping:
                if newly_pressed & mask:
                    self._emit_controller_action(action)

            lx = state.Gamepad.sThumbLX
            ly = state.Gamepad.sThumbLY
            threshold = 16000

            axes = {
                "left": lx < -threshold,
                "right": lx > threshold,
                "up": ly > threshold,
                "down": ly < -threshold,
            }

            for action, active in axes.items():
                if active and not self._controller_axis_state[action]:
                    self._controller_axis_state[action] = True
                    self._emit_controller_action(action)
                elif not active:
                    self._controller_axis_state[action] = False

            self._last_controller_buttons[user_index] = buttons

        if not connected:
            for action in self._controller_axis_state:
                self._controller_axis_state[action] = False

        # Tell the caller whether XInput actually found a connected pad.
        # Without this return value the legacy WinMM fallback was being
        # polled even when XInput was active, allowing the same controller
        # to generate a false continuous RIGHT input.
        return connected

    def _poll_windows_legacy_controller(self):
        """Fallback for Windows controllers that are not exposed through XInput."""
        if self._windows_joygetposex is None or self._windows_joy_id is None:
            return

        try:
            info = self._windows_joy_info_type()
            info.dwSize = ctypes.sizeof(self._windows_joy_info_type)
            info.dwFlags = 0xFF  # JOY_RETURNALL
            if self._windows_joygetposex(self._windows_joy_id, ctypes.byref(info)) != 0:
                return

            buttons = info.dwButtons

            # Establish button/POV state before generating any input.
            # Axis centre comes from the device capabilities, not the first
            # live sample, so a non-centred startup sample cannot become the
            # permanent centre and cause phantom movement.
            if not self._windows_joy_calibrated:
                self._last_windows_joy_buttons = buttons
                self._last_windows_joy_pov = info.dwPOV
                self._windows_joy_calibrated = True
                return

            previous = self._last_windows_joy_buttons
            newly_pressed = buttons & ~previous

            # Standard Windows joystick button numbering is 1-based here.
            # A=button 1, LB=button 5, RB=button 6, Start=button 8.
            mapping = (
                (1 << 0, "launch"),      # A
                (1 << 3, "toggle_installed"),  # Y
                (1 << 4, "filter_next"), # LB
                (1 << 5, "filter_next"), # RB
                (1 << 7, "sort"),        # Start
            )
            for mask, action in mapping:
                if newly_pressed & mask:
                    self._emit_controller_action(action)

            pov = info.dwPOV
            if pov != 0xFFFF:
                if 0 <= pov < 4500 or 31500 <= pov <= 36000:
                    direction = "up"
                elif 4500 <= pov < 13500:
                    direction = "right"
                elif 13500 <= pov < 22500:
                    direction = "down"
                else:
                    direction = "left"
                if self._last_windows_joy_pov == 0xFFFF:
                    self._emit_controller_action(direction)
            self._last_windows_joy_pov = pov

            # Use the advertised axis range rather than assuming 0..65535.
            # Only report stick movement outside a proportional deadzone.
            xmin = getattr(self, "_windows_joy_xmin", 0)
            xmax = getattr(self, "_windows_joy_xmax", 65535)
            ymin = getattr(self, "_windows_joy_ymin", 0)
            ymax = getattr(self, "_windows_joy_ymax", 65535)
            center_x = (xmin + xmax) // 2
            center_y = (ymin + ymax) // 2
            deadzone_x = max(4000, int((xmax - xmin) * 0.22))
            deadzone_y = max(4000, int((ymax - ymin) * 0.22))
            x = info.dwXpos
            y = info.dwYpos
            axes = {
                "left": x < center_x - deadzone_x,
                "right": x > center_x + deadzone_x,
                "up": y < center_y - deadzone_y,
                "down": y > center_y + deadzone_y,
            }
            for action, active in axes.items():
                if active and not self._controller_axis_state[action]:
                    self._controller_axis_state[action] = True
                    self._emit_controller_action(action)
                elif not active:
                    self._controller_axis_state[action] = False

            self._last_windows_joy_buttons = buttons
        except Exception as error:
            print("Windows legacy controller error:", error)

    def poll_controller_input(self):
        # Controller polling must never be allowed to terminate the Tkinter
        # main loop.  Steam Deck can expose devices with different event
        # layouts, and a malformed/unavailable event should simply be ignored.
        try:
            if os.name == "nt":
                # Windows SDL is owned exclusively by the worker thread.
                # Tk only drains a small queue of already-decoded actions.
                self._drain_controller_worker_queue()
            else:
                self._refresh_controller_identity()
                self._poll_linux_controller()
                self._poll_linux_joystick()
        except (OSError, struct.error, ValueError, TypeError):
            pass
        except Exception as error:
            # Keep the launcher alive even if a controller driver reports an
            # unexpected event format.
            print("Controller polling error:", error)
            if os.name == "nt":
                self._windows_xinput = None
        finally:
            try:
                if self.root.winfo_exists():
                    self.root.after(30, self.poll_controller_input)
            except tk.TclError:
                pass

    # ------------------------------------------------------------
    # DATA / FILTER / SORT
    # ------------------------------------------------------------

    def rebuild_games(self):
        mode = self.filter_names[self.filter_index]
        if mode == "ALL":
            games = list(GAMES)
        else:
            games = [g for g in GAMES if g["collection"] == mode]

        if self.hide_uninstalled:
            games = [g for g in games if self.install_status.get(g["name"], False)]

        sort_mode = self.sort_modes[self.sort_index]
        if sort_mode == "STORY ORDER":
            order = {name: i for i, name in enumerate(STORY_ORDER)}
            games.sort(key=lambda g: order.get(g["name"], 999))
        elif sort_mode == "ORIGINAL RELEASE":
            games.sort(key=lambda g: g["release"])
        elif sort_mode == "COLLECTION ORDER":
            games.sort(key=lambda g: g["collection_order"])
        else:
            games.sort(key=lambda g: g["name"].lower())

        self.games = games
        if self.selected >= len(self.games):
            self.selected = max(0, len(self.games) - 1)
        self.scroll_offset = min(
            self.scroll_offset,
            max(0, len(self.games) - self.visible_rows),
        )

    def current_game(self):
        if not self.games:
            return None
        return self.games[self.selected]

    def set_filter(self, index):
        self.filter_index = index % len(self.filter_names)
        self.selected = 0
        self.scroll_offset = 0
        self.mouse_selected_once = False
        self.rebuild_games()
        self.load_selected_background()
        self.draw()

    def cycle_filter(self, direction):
        self.set_filter(self.filter_index + direction)

    def cycle_sort(self):
        self.sort_index = (self.sort_index + 1) % len(self.sort_modes)
        self.selected = 0
        self.scroll_offset = 0
        self.mouse_selected_once = False
        self.rebuild_games()
        self.load_selected_background()
        self.draw()

    def move_selection(self, direction):
        if not self.games:
            return

        new_selected = max(
            0,
            min(self.selected + direction, len(self.games) - 1),
        )
        if new_selected == self.selected:
            return

        self.selected = new_selected

        if self.selected < self.scroll_offset:
            self.scroll_offset = self.selected
        elif self.selected >= self.scroll_offset + self.visible_rows:
            self.scroll_offset = (
                self.selected - self.visible_rows + 1
            )

        self.mouse_selected_once = False
        # Give the UI a short exclusive window while scrolling so the
        # background animation cannot compete with fullscreen redraws.
        self.background_pause_until = time.perf_counter() + 0.14
        self.load_selected_background()
        self.request_draw()

    # ------------------------------------------------------------
    # STEAM
    # ------------------------------------------------------------

    def launch_selected(self):
        game = self.current_game()
        if not game:
            return

        # An exe chosen by hand always wins: any game, any location.
        chosen = self.custom_game_exes.get(game["name"])
        if chosen:
            if not os.path.isfile(chosen):
                self.show_notice(f"CAN'T LAUNCH: CHOSEN EXE NOT FOUND — {chosen}")
                return
            if self._launch_executable(chosen):
                self.close_launcher()
                return
            self.show_notice(f"CAN'T LAUNCH {os.path.basename(chosen)}"
                             + ("" if os.name == "nt" else " — IS WINE INSTALLED?"))
            return

        # A copy found by the folder scan (or assigned by hand) that Steam
        # doesn't have installed is started from its own executable.
        if not self.steam_installed.get(game["name"], False):
            folder = self.custom_game_dirs.get(game["name"])
            if folder:
                exe = self._game_executable(game["name"])
                if exe is None:
                    names = ", ".join(GAME_EXECUTABLES.get(game["name"], [])) or "a known .exe"
                    self.show_notice(f"CAN'T LAUNCH: NO {names} FOUND IN {folder}")
                    return
                if self._launch_executable(exe):
                    self.close_launcher()
                    return
                self.show_notice(f"CAN'T LAUNCH {os.path.basename(exe)}"
                                 + ("" if os.name == "nt" else " — IS WINE INSTALLED?"))
                return

        if not game["steam"]:
            print("This game does not have a standalone Steam launch ID.")
            return

        app_id = str(game["steam"])
        uri = "steam://run/" + app_id

        if os.name == "nt":
            # Windows: use the Steam URI through the shell.
            try:
                os.startfile(uri)
                self.close_launcher()
                return
            except OSError:
                pass
        else:
            # Steam Deck / Linux: prefer the Steam command, then xdg-open.
            steam = shutil.which("steam")
            candidates = []
            if steam:
                candidates.append([steam, "-applaunch", app_id])
            candidates.append(["xdg-open", uri])

            for command in candidates:
                try:
                    subprocess.Popen(
                        command,
                        start_new_session=True,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    self.close_launcher()
                    return
                except (OSError, FileNotFoundError):
                    continue

        print("Could not launch Steam app:", app_id)

    # ------------------------------------------------------------
    # STEAM INSTALL STATUS
    # ------------------------------------------------------------

    def _steam_roots(self):
        """Return likely Steam installation roots on Windows/Linux/Steam Deck."""
        roots = []

        if os.name == "nt":
            try:
                import winreg
                for hive, key_name in (
                    (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
                    (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam"),
                    (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam"),
                ):
                    try:
                        with winreg.OpenKey(hive, key_name) as key:
                            for value_name in ("SteamPath", "InstallPath"):
                                try:
                                    value, _ = winreg.QueryValueEx(key, value_name)
                                    if value:
                                        roots.append(os.path.expandvars(value))
                                except OSError:
                                    pass
                    except OSError:
                        pass

            except Exception:
                pass

            roots.extend([
                os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)") + r"\Steam",
                os.environ.get("PROGRAMFILES", r"C:\Program Files") + r"\Steam",
            ])
        else:
            home = os.path.expanduser("~")
            roots.extend([
                os.path.join(home, ".steam", "steam"),
                os.path.join(home, ".local", "share", "Steam"),
                os.path.join(home, ".steam", "root"),
                os.path.join(home, ".steam", "debian-installation"),
            ])

        # Extra library folders the user added with GAME FOLDERS.
        roots.extend(self.custom_library_dirs)

        # Add Steam roots found from the standard libraryfolders.vdf file.
        library_files = []
        for root in list(roots):
            if root:
                library_files.extend([
                    os.path.join(root, "steamapps", "libraryfolders.vdf"),
                    os.path.join(root, "config", "libraryfolders.vdf"),
                ])

        for vf in library_files:
            if not os.path.isfile(vf):
                continue
            try:
                text = Path(vf).read_text(encoding="utf-8", errors="ignore")
                # Modern VDF stores library paths as: "path" "C:\\SteamLibrary"
                import re
                for match in re.finditer(r'"path"\s+"((?:\\.|[^"\\])*)"', text):
                    path = match.group(1).replace("\\\\", "\\")
                    if path:
                        roots.append(path)
            except (OSError, ValueError, UnicodeError):
                pass

        unique = []
        seen = set()
        for root in roots:
            if not root:
                continue
            root = os.path.normpath(os.path.expanduser(root))
            key = os.path.normcase(root)
            if key not in seen:
                seen.add(key)
                unique.append(root)
        return unique

    def _steam_app_installed(self, app_id):
        if not app_id:
            return False
        manifest_name = "appmanifest_" + str(app_id) + ".acf"
        for root in self._steam_roots():
            manifest = os.path.join(root, "steamapps", manifest_name)
            try:
                if os.path.isfile(manifest):
                    return True
            except OSError:
                continue
        return False

    def refresh_install_status(self):
        """Detect which listed Steam apps are installed on this machine."""
        self.install_status = {}
        # Installed according to Steam's own manifests (launch via Steam).
        self.steam_installed = {}
        checked = {}
        for game in GAMES:
            app_id = game.get("steam")
            on_steam = False
            if app_id is not None:
                if app_id not in checked:
                    checked[app_id] = self._steam_app_installed(app_id)
                on_steam = checked[app_id]
            self.steam_installed[game["name"]] = on_steam
            manual_dir = self.custom_game_dirs.get(game["name"])
            manual_exe = self.custom_game_exes.get(game["name"])
            self.install_status[game["name"]] = (
                on_steam
                or bool(manual_dir and os.path.isdir(manual_dir))
                or bool(manual_exe and os.path.isfile(manual_exe))
            )

    def _game_executable(self, game_name):
        """Path of the game's executable in its assigned folder, if any.

        Looks in the folder and up to three levels below it (e.g. MGS2
        Substance keeps its exe in bin/), so assigning the game's top-level
        folder by hand works too. Shallower matches win, then the order of
        names in GAME_EXECUTABLES.
        """
        chosen = self.custom_game_exes.get(game_name)
        if chosen and os.path.isfile(chosen):
            return chosen
        folder = self.custom_game_dirs.get(game_name)
        if not folder or not os.path.isdir(folder):
            return None
        names = [n.lower() for n in GAME_EXECUTABLES.get(game_name, [])]
        if not names:
            return None
        best = None
        base_depth = os.path.normpath(folder).count(os.sep)
        for dirpath, dirnames, filenames in os.walk(folder):
            depth = os.path.normpath(dirpath).count(os.sep) - base_depth
            if depth >= 3:
                dirnames[:] = []
            dirnames[:] = [d for d in dirnames if d.lower() not in SCAN_SKIP_DIRS]
            for filename in filenames:
                lower = filename.lower()
                if lower in names:
                    rank = (depth, names.index(lower))
                    if best is None or rank < best[0]:
                        best = (rank, os.path.join(dirpath, filename))
            if best is not None and best[0][0] <= depth:
                break
        return best[1] if best else None

    @staticmethod
    def _wine_prefix_for(exe):
        """The Wine prefix an exe lives in (folder holding drive_c and
        system.reg), or None. Lets the Linux build start a game inside the
        prefix it was installed in (e.g. a Lutris prefix) instead of ~/.wine."""
        current = os.path.dirname(os.path.abspath(exe))
        while True:
            if os.path.basename(current).lower() == "drive_c":
                prefix = os.path.dirname(current)
                if os.path.isfile(os.path.join(prefix, "system.reg")):
                    return prefix
            parent = os.path.dirname(current)
            if parent == current:
                return None
            current = parent

    def _linux_exe_command(self, exe):
        """(command, extra environment) to run a Windows exe on Linux."""
        env = {}
        prefix = self._wine_prefix_for(exe)
        if prefix:
            env["WINEPREFIX"] = prefix
        # Prefixes made by Proton/umu (Lutris' default runner) have a
        # "steamuser" account; running them with plain Wine can upgrade or
        # break them, so use umu-run when it's available.
        proton_prefix = bool(prefix) and os.path.isdir(os.path.join(prefix, "drive_c", "users", "steamuser"))
        umu = shutil.which("umu-run") or next(
            (p for p in (os.path.expanduser("~/.local/share/lutris/runtime/umu/umu-run"),)
             if os.path.isfile(p) and os.access(p, os.X_OK)), None)
        if proton_prefix and umu:
            env.setdefault("GAMEID", "umu-default")
            return [umu, exe], env
        runner = shutil.which("wine") or shutil.which("wine64")
        if not runner:
            return None, env
        return [runner, exe], env

    def _launch_executable(self, exe):
        """Start a game executable directly (for copies Steam doesn't know)."""
        folder = os.path.dirname(exe)
        env = None
        if os.name == "nt":
            command = [exe]
        else:
            command, extra = self._linux_exe_command(exe)
            if not command:
                return False
            env = dict(os.environ, **extra)
        try:
            subprocess.Popen(
                command,
                cwd=folder,
                env=env,
                start_new_session=(os.name != "nt"),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True
        except OSError:
            return False

    # ------------------------------------------------------------
    # SETTINGS: HIDE UNINSTALLED / GAME FOLDERS
    # ------------------------------------------------------------

    def _load_settings(self):
        try:
            with open(self._settings_file, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return
        if not isinstance(data, dict):
            return
        self.hide_uninstalled = bool(data.get("hide_uninstalled", False))
        last = data.get("last_browse_dir")
        self.last_browse_dir = last if isinstance(last, str) and last else None
        libs = data.get("library_dirs", [])
        if isinstance(libs, list):
            self.custom_library_dirs = [str(p) for p in libs if isinstance(p, str) and p]
        known = {g["name"] for g in GAMES}

        def game_paths(key):
            value = data.get(key, {})
            if not isinstance(value, dict):
                return {}
            return {
                str(k): str(v) for k, v in value.items()
                if k in known and isinstance(v, str) and v
            }

        self.custom_game_dirs = game_paths("game_dirs")
        self.custom_game_exes = game_paths("game_exes")

    def _save_settings(self):
        data = {
            "hide_uninstalled": self.hide_uninstalled,
            "library_dirs": self.custom_library_dirs,
            "game_dirs": self.custom_game_dirs,
            "game_exes": self.custom_game_exes,
            "last_browse_dir": self.last_browse_dir,
        }
        try:
            with open(self._settings_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4)
        except OSError as error:
            print("Could not save launcher settings:", error)

    def _apply_game_list_change(self, keep_game=None):
        """Rebuild the list after a filter/install change, keeping the
        selected game selected when it is still visible."""
        self.rebuild_games()
        if keep_game is not None:
            for index, game in enumerate(self.games):
                if game["name"] == keep_game:
                    self.selected = index
                    break
            else:
                self.selected = 0
        self.selected = max(0, min(self.selected, len(self.games) - 1))
        if self.selected < self.scroll_offset:
            self.scroll_offset = self.selected
        elif self.selected >= self.scroll_offset + self.visible_rows:
            self.scroll_offset = self.selected - self.visible_rows + 1
        self.scroll_offset = max(0, min(self.scroll_offset, max(0, len(self.games) - self.visible_rows)))
        self.mouse_selected_once = False
        self.load_selected_background()
        self.draw()

    def show_notice(self, text, seconds=6.0):
        print(text)
        self._notice = (text, time.monotonic() + seconds)
        self.request_draw()
        self.root.after(int(seconds * 1000) + 50, self.request_draw)

    def draw_notice(self):
        if not self._notice:
            return
        text, expires = self._notice
        if time.monotonic() > expires:
            self._notice = None
            return
        self.rounded_panel(30, 594, 1250, 628, PANEL_RADIUS, DARK_GREEN, BRIGHT_GREEN, 2)
        self.text(640, 611, self._fit_text(text, 12, 1180, True), BRIGHT_GREEN, 12, "center", True)

    def toggle_hide_uninstalled(self, event=None):
        current = self.current_game()
        self.hide_uninstalled = not self.hide_uninstalled
        self._save_settings()
        self._apply_game_list_change(current["name"] if current else None)
        return "break"

    @staticmethod
    def _resolve_steam_library(path):
        """Return the Steam library root for a chosen folder, or None.

        Accepts the library root itself, its steamapps folder, or any
        folder inside it (e.g. steamapps/common/<game>).
        """
        current = os.path.normpath(os.path.abspath(os.path.expanduser(path)))
        while True:
            if os.path.basename(current).lower() == "steamapps":
                return os.path.dirname(current)
            for name in ("steamapps", "SteamApps"):
                if os.path.isdir(os.path.join(current, name)):
                    return current
            parent = os.path.dirname(current)
            if parent == current:
                return None
            current = parent

    # ------------------------------------------------------------
    # GAME FOLDERS PAGE
    # Drawn on the main canvas like the game list, so it shares the
    # background, artwork, panels and controls of the rest of the app.
    # ------------------------------------------------------------

    FP_ROWS = 6

    def _folder_entries(self):
        entries = []
        for path in self.custom_library_dirs:
            entries.append({"kind": "library", "key": path, "label": "STEAM LIBRARY",
                            "path": path, "ok": os.path.isdir(path), "game": None})
        for game in GAMES:
            path = self.custom_game_exes.get(game["name"])
            if path:
                entries.append({"kind": "exe", "key": game["name"], "label": game["name"] + "  ·  CHOSEN EXE",
                                "path": path, "ok": os.path.isfile(path), "game": game})
            path = self.custom_game_dirs.get(game["name"])
            if path:
                entries.append({"kind": "game", "key": game["name"], "label": game["name"],
                                "path": path, "ok": os.path.isdir(path), "game": game})
        return entries

    def open_game_folders(self, event=None):
        if self.page == "folders":
            self._fp_back()
            return "break"
        self.page = "folders"
        self.hover_index = None
        mode = "scan" if self._scan_state is not None else "list"
        self.fp = {
            "mode": mode, "focus": "buttons", "sel": 0, "scroll": 0, "btn": 0,
            "hover": None, "message": "", "items": [],
            "browse_path": None, "assign_path": None,
        }
        self._fp_reload_items()
        self.draw()
        return "break"

    def choose_exe_for_current(self):
        """Shortcut from the game list: choose the selected game's .exe."""
        game = self.current_game()
        if game is None:
            return
        self.open_game_folders()
        self.start_exe_pick(game["name"])

    def close_game_folders(self):
        if self._scan_state is not None:
            self._cancel_scan()
        self.page = "games"
        self.fp = None
        self.draw()

    def _fp_set_mode(self, mode, focus=None, message=None):
        fp = self.fp
        fp["mode"] = mode
        fp["sel"] = 0
        fp["scroll"] = 0
        fp["btn"] = 0
        fp["hover"] = None
        if focus:
            fp["focus"] = focus
        if message is not None:
            fp["message"] = message
        self._fp_reload_items()
        self.request_draw()

    # ---------- list contents ----------

    @staticmethod
    def _drive_roots():
        if hasattr(os, "listdrives"):
            try:
                return list(os.listdrives())
            except OSError:
                pass
        return [f"{c}:\\" for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if os.path.exists(f"{c}:\\")]

    @staticmethod
    def _parent_dir(path):
        if not path:
            return None
        parent = os.path.dirname(os.path.normpath(path))
        if os.path.normcase(parent) == os.path.normcase(os.path.normpath(path)):
            # At a filesystem root: Windows goes up to the drive list.
            return "" if os.name == "nt" else None
        return parent

    def _fp_reload_items(self):
        fp = self.fp
        mode = fp["mode"]
        items = []
        if mode == "list":
            for entry in self._folder_entries():
                items.append(entry)
        elif mode == "browse":
            path = fp["browse_path"]
            parent = self._parent_dir(path)
            if parent is not None:
                items.append({"label": "▲  PARENT FOLDER", "path": parent, "up": True})
            if path == "":
                for drive in self._drive_roots():
                    items.append({"label": drive, "path": drive})
            else:
                names = []
                exes = []
                picking = bool(fp.get("exe_for"))
                try:
                    with os.scandir(path) as it:
                        for entry in it:
                            try:
                                if entry.is_dir():
                                    names.append(entry.name)
                                elif picking and entry.name.lower().endswith(".exe") and entry.is_file():
                                    exes.append(entry.name)
                            except OSError:
                                continue
                except OSError as error:
                    fp["message"] = f"CAN'T OPEN THIS FOLDER ({error.strerror or 'ERROR'})"
                names.sort(key=lambda n: (n.startswith("."), n.lower()))
                # When choosing a game's exe, its known names come first.
                known = {n.lower() for n in GAME_EXECUTABLES.get(fp.get("exe_for") or "", [])}
                exes.sort(key=lambda n: (n.lower() not in known, n.lower()))
                for name in exes:
                    items.append({"label": name, "path": os.path.join(path, name), "exe": True,
                                  "known": name.lower() in known})
                for name in names:
                    items.append({"label": name, "path": os.path.join(path, name)})
        elif mode == "scan":
            state = self._scan_state or {}
            found = state.get("found", {})
            for game in GAMES:
                if game["name"] in found:
                    items.append({"label": game["name"], "path": sorted(found[game["name"]], key=len)[0],
                                  "game": game})
            for lib in state.get("libraries", []):
                items.append({"label": "STEAM LIBRARY", "path": lib})
        elif mode in ("assign", "pickgame"):
            for game in GAMES:
                items.append({"label": game["name"], "game": game,
                              "installed": self.install_status.get(game["name"], False)})
        fp["items"] = items
        fp["sel"] = max(0, min(fp["sel"], len(items) - 1))
        self._fp_clamp_scroll()

    def _fp_clamp_scroll(self):
        fp = self.fp
        rows = self.FP_ROWS
        count = len(fp["items"])
        if fp["sel"] < fp["scroll"]:
            fp["scroll"] = fp["sel"]
        elif fp["sel"] >= fp["scroll"] + rows:
            fp["scroll"] = fp["sel"] - rows + 1
        fp["scroll"] = max(0, min(fp["scroll"], max(0, count - rows)))

    def _fp_buttons(self):
        """(label, callback, enabled) for the right-hand action column."""
        fp = self.fp
        mode = fp["mode"]
        if mode == "list":
            return [
                ("SCAN A FOLDER", self._fp_start_browse, True),
                ("CHOOSE GAME .EXE", lambda: self._fp_set_mode("pickgame", "list", ""), True),
                ("REMOVE SELECTED", self._fp_remove_selected, bool(fp["items"])),
                ("RESCAN", self._rescan_installs, True),
                ("BACK TO GAMES", self.close_game_folders, True),
            ]
        if mode == "browse" and fp.get("exe_for"):
            current = fp["items"][fp["sel"]] if fp["items"] else {}
            return [
                ("USE SELECTED EXE", self._fp_use_selected_exe, bool(current.get("exe"))),
                ("OPEN FOLDER", self._fp_open_selected, bool(current) and not current.get("exe")),
                ("PARENT FOLDER", self._fp_parent, self._parent_dir(fp["browse_path"]) is not None),
                ("CANCEL", self._fp_cancel_exe_pick, True),
            ]
        if mode == "pickgame":
            return [
                ("CHOOSE ITS .EXE", self._fp_pickgame_selected, bool(fp["items"])),
                ("CANCEL", lambda: self._fp_set_mode("list", "buttons", ""), True),
            ]
        if mode == "browse":
            return [
                ("SCAN THIS FOLDER", self._fp_scan_here, bool(fp["browse_path"])),
                ("OPEN SELECTED", self._fp_open_selected, bool(fp["items"])),
                ("PARENT FOLDER", self._fp_parent, self._parent_dir(fp["browse_path"]) is not None),
                ("CANCEL", lambda: self._fp_set_mode("list", "buttons", ""), True),
            ]
        if mode == "scan":
            return [("CANCEL SCAN", self._cancel_scan, True)]
        if mode == "assign":
            return [
                ("ASSIGN TO GAME", self._fp_assign_selected, bool(fp["items"])),
                ("CANCEL", lambda: self._fp_set_mode("list", "buttons"), True),
            ]
        return []

    # ---------- actions ----------

    def _fp_start_browse(self):
        start = self.last_browse_dir if self.last_browse_dir and os.path.isdir(self.last_browse_dir) \
            else os.path.expanduser("~")
        self.fp["browse_path"] = os.path.normpath(start)
        self._fp_set_mode("browse", "list", "")

    def _fp_open(self, path):
        fp = self.fp
        fp["browse_path"] = path if path == "" else os.path.normpath(path)
        fp["message"] = ""
        fp["sel"] = 0
        fp["scroll"] = 0
        self._fp_reload_items()
        if fp.get("exe_for"):
            self._fp_select_exe()
        self.request_draw()

    def _fp_open_selected(self):
        fp = self.fp
        if fp["items"]:
            self._fp_open(fp["items"][fp["sel"]]["path"])

    def _fp_parent(self):
        fp = self.fp
        parent = self._parent_dir(fp["browse_path"])
        if parent is None:
            return
        child = fp["browse_path"]
        self._fp_open(parent)
        # Keep the folder we came out of selected.
        for index, item in enumerate(fp["items"]):
            if not item.get("up") and os.path.normcase(item["path"]) == os.path.normcase(child or ""):
                fp["sel"] = index
                self._fp_clamp_scroll()
                break

    def _fp_scan_here(self):
        path = self.fp["browse_path"]
        if not path:
            return
        self.last_browse_dir = path
        self._save_settings()
        self._start_scan(path)

    def _fp_remove_selected(self):
        fp = self.fp
        if not fp["items"]:
            return
        entry = fp["items"][fp["sel"]]
        if entry["kind"] == "library":
            self.custom_library_dirs = [p for p in self.custom_library_dirs if p != entry["key"]]
        elif entry["kind"] == "exe":
            self.custom_game_exes.pop(entry["key"], None)
        else:
            self.custom_game_dirs.pop(entry["key"], None)
        self._after_folder_change("REMOVED " + entry["label"])
        if not fp["items"]:
            fp["focus"] = "buttons"

    def _fp_assign_selected(self):
        fp = self.fp
        if not fp["items"] or not fp["assign_path"]:
            return
        name = fp["items"][fp["sel"]]["game"]["name"]
        self.custom_game_dirs[name] = fp["assign_path"]
        fp["mode"] = "list"
        self._after_folder_change("ASSIGNED FOLDER TO " + name)

    def start_exe_pick(self, game_name):
        """Open the folder browser to choose game_name's executable."""
        fp = self.fp
        fp["exe_for"] = game_name
        current = self.custom_game_exes.get(game_name) or self._game_executable(game_name)
        if current and os.path.isdir(os.path.dirname(current)):
            start = os.path.dirname(current)
        elif self.custom_game_dirs.get(game_name) and os.path.isdir(self.custom_game_dirs[game_name]):
            start = self.custom_game_dirs[game_name]
        elif self.last_browse_dir and os.path.isdir(self.last_browse_dir):
            start = self.last_browse_dir
        else:
            start = os.path.expanduser("~")
        fp["browse_path"] = os.path.normpath(start)
        self._fp_set_mode("browse", "list", "")
        self._fp_select_exe(current)

    def _fp_select_exe(self, current=None):
        """In the exe picker, pre-select the current choice, else the
        first .exe in the folder (the game's known names sort first)."""
        fp = self.fp
        for index, item in enumerate(fp["items"]):
            if current and os.path.normcase(item["path"]) == os.path.normcase(current):
                fp["sel"] = index
                break
        else:
            for index, item in enumerate(fp["items"]):
                if item.get("exe"):
                    fp["sel"] = index
                    break
        self._fp_clamp_scroll()

    def _fp_pickgame_selected(self):
        fp = self.fp
        if fp["items"]:
            self.start_exe_pick(fp["items"][fp["sel"]]["game"]["name"])

    def _fp_use_selected_exe(self):
        fp = self.fp
        if not fp["items"] or not fp.get("exe_for"):
            return
        item = fp["items"][fp["sel"]]
        if not item.get("exe"):
            return
        name = fp.pop("exe_for")
        self.custom_game_exes[name] = item["path"]
        self.last_browse_dir = os.path.dirname(item["path"])
        fp["mode"] = "list"
        fp["focus"] = "buttons"
        self._after_folder_change(f"{name} WILL LAUNCH {item['label']}")

    def _fp_cancel_exe_pick(self):
        self.fp.pop("exe_for", None)
        self._fp_set_mode("list", "buttons", "")

    def _fp_activate_row(self):
        fp = self.fp
        mode = fp["mode"]
        if mode == "browse" and fp.get("exe_for") and fp["items"] and fp["items"][fp["sel"]].get("exe"):
            self._fp_use_selected_exe()
        elif mode == "browse":
            self._fp_open_selected()
        elif mode == "pickgame":
            self._fp_pickgame_selected()
        elif mode == "assign":
            self._fp_assign_selected()
        elif mode == "list":
            fp["focus"] = "buttons"
            self.request_draw()

    def _fp_activate_button(self, index=None):
        buttons = self._fp_buttons()
        if not buttons:
            return
        index = self.fp["btn"] if index is None else index
        index = max(0, min(index, len(buttons) - 1))
        _label, callback, enabled = buttons[index]
        if enabled:
            callback()

    def _fp_back(self):
        fp = self.fp
        mode = fp["mode"]
        if mode == "scan":
            self._cancel_scan()
        elif mode == "browse" and fp.get("exe_for"):
            self._fp_cancel_exe_pick()
        elif mode == "browse":
            self._fp_set_mode("list", "buttons", "")
        elif mode in ("assign", "pickgame"):
            self._fp_set_mode("list", "buttons")
        else:
            self.close_game_folders()

    def _fp_input(self, action):
        """Keyboard / controller input while the folders page is open."""
        fp = self.fp
        if action in ("up", "down"):
            step = -1 if action == "up" else 1
            if fp["focus"] == "list" and fp["items"]:
                fp["sel"] = max(0, min(len(fp["items"]) - 1, fp["sel"] + step))
                self._fp_clamp_scroll()
            elif fp["focus"] == "buttons":
                count = len(self._fp_buttons())
                fp["btn"] = max(0, min(count - 1, fp["btn"] + step))
        elif action == "left":
            if fp["items"]:
                fp["focus"] = "list"
        elif action == "right":
            fp["focus"] = "buttons"
        elif action == "switch":
            fp["focus"] = "buttons" if fp["focus"] == "list" or not fp["items"] else "list"
        elif action == "launch":
            if fp["focus"] == "list" and fp["items"]:
                self._fp_activate_row()
            else:
                self._fp_activate_button()
            return
        elif action == "back":
            self._fp_back()
            return
        elif action == "up_folder":
            if fp["mode"] == "browse":
                self._fp_parent()
            else:
                self._fp_back()
            return
        elif action == "delete":
            if fp["mode"] == "list":
                self._fp_remove_selected()
            return
        elif action == "scan":
            if fp["mode"] == "browse" and fp.get("exe_for"):
                return
            if fp["mode"] == "browse":
                self._fp_scan_here()
            elif fp["mode"] == "list":
                self._fp_start_browse()
            return
        else:
            return
        self.request_draw()

    # ---------- mouse ----------

    def _fp_hit(self, x, y):
        fp = self.fp
        if 30 <= x <= 150 and 78 <= y <= 110:
            return ("back", None)
        for row in range(self.FP_ROWS):
            index = fp["scroll"] + row
            if index >= len(fp["items"]):
                break
            top = 140 + row * 50
            if 30 <= x <= 730 and top <= y <= top + 42:
                return ("row", index)
        for index in range(len(self._fp_buttons())):
            top = 140 + index * 50
            if 750 <= x <= 1250 and top <= y <= top + 42:
                return ("btn", index)
        return None

    def _fp_mouse_move(self, x, y):
        hit = self._fp_hit(x, y)
        if hit != self.fp["hover"]:
            self.fp["hover"] = hit
            self.request_draw()

    def _fp_mouse_click(self, x, y):
        fp = self.fp
        hit = self._fp_hit(x, y)
        if hit is None:
            return
        kind, index = hit
        if kind == "back":
            self._fp_back()
        elif kind == "btn":
            fp["focus"] = "buttons"
            fp["btn"] = index
            self._fp_activate_button(index)
            self.request_draw()
        elif kind == "row":
            # First click selects, a second click on the selected row opens it
            # (the same behaviour as the game list).
            if fp["focus"] == "list" and fp["sel"] == index:
                self._fp_activate_row()
            else:
                fp["focus"] = "list"
                fp["sel"] = index
                self.request_draw()

    def mouse_wheel(self, event):
        if self.page != "folders":
            return
        fp = self.fp
        if getattr(event, "num", None) == 4 or getattr(event, "delta", 0) > 0:
            step = -1
        else:
            step = 1
        if fp["items"]:
            fp["focus"] = "list"
            fp["sel"] = max(0, min(len(fp["items"]) - 1, fp["sel"] + step))
            self._fp_clamp_scroll()
            self.request_draw()

    # ---------- drawing ----------

    def _fit_text(self, value, size, max_width, bold=False, keep_end=False):
        """Shorten value with an ellipsis so it fits max_width base pixels."""
        scale = (self.canvas.winfo_width() / BASE_WIDTH + self.canvas.winfo_height() / BASE_HEIGHT) / 2.0
        px = max(1, int(round(size * scale)))
        key = (px, bold)
        font = self._fit_fonts.get(key)
        if font is None:
            font = tkfont.Font(family="DejaVu Sans", size=px, weight="bold" if bold else "normal")
            self._fit_fonts[key] = font
        limit = max_width * self.canvas.winfo_width() / BASE_WIDTH
        if font.measure(value) <= limit:
            return value
        lo, hi = 0, len(value)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            candidate = ("…" + value[-mid:]) if keep_end else (value[:mid] + "…")
            if font.measure(candidate) <= limit:
                lo = mid
            else:
                hi = mid - 1
        return ("…" + value[-lo:]) if keep_end else (value[:lo] + "…")

    def _draw_art_in(self, filename, x, y, w, h):
        image = self.art_images.get(filename)
        if image is None:
            return
        sx = self.canvas.winfo_width() / BASE_WIDTH
        sy = self.canvas.winfo_height() / BASE_HEIGHT
        tw, th = max(1, int(round(w * sx))), max(1, int(round(h * sy)))
        key = (filename, tw, th)
        shown = self.art_display_cache.get(key)
        if shown is None:
            iw, ih = image.size
            scale = min(tw / iw, th / ih)
            resized = image.resize((max(1, int(iw * scale)), max(1, int(ih * scale))), Image.Resampling.LANCZOS)
            shown = ImageTk.PhotoImage(resized)
            self.art_display_cache[key] = shown
        px, py = self.canvas_point(x + (w - shown.width() / sx) / 2, y + (h - shown.height() / sy) / 2)
        self.canvas.create_image(px, py, image=shown, anchor="nw", tags="ui")

    def _fp_row_panel(self, index, top, selected, hovered):
        left = 70 if selected else 30
        self.rounded_panel(
            left, top, 730, top + 42, PANEL_RADIUS,
            DARK_GREEN if selected else DARK_GREY,
            BRIGHT_GREEN if selected else (LIGHT_GREY if hovered else GREY),
            2 if selected else 1,
        )
        if selected:
            self.line(left - 16, top, left - 16, top + 42, BRIGHT_GREEN, 3)
        return left

    def draw_folders_page(self):
        fp = self.fp
        mode = fp["mode"]
        hover = fp["hover"]
        list_focus = fp["focus"] == "list"

        # --- top bar: BACK, page title, installed count ---
        back_hover = hover == ("back", None)
        self.rounded_panel(30, 78, 150, 110, PANEL_RADIUS, DARK_GREY,
                           LIGHT_GREY if back_hover else GREY, 1)
        self.text(90, 94, "◀ BACK", WHITE if back_hover else LIGHT_GREY, 13, "center", True)

        titles = {
            "list": "GAME FOLDERS",
            "browse": "CHOOSE A FOLDER TO SCAN",
            "scan": "SCANNING FOR GAMES",
            "assign": "WHICH GAME IS IN THIS FOLDER?",
            "pickgame": "CHOOSE A GAME TO SET ITS .EXE",
        }
        title = titles[mode]
        if mode == "browse" and fp.get("exe_for"):
            title = "CHOOSE THE .EXE FOR " + fp["exe_for"]
        self.rounded_panel(160, 78, 730, 110, PANEL_RADIUS, DARK_GREEN, BRIGHT_GREEN, 2)
        self.text(445, 94, self._fit_text(title, 13, 550, True), BRIGHT_GREEN, 13, "center", True)

        installed = sum(1 for g in GAMES if self.install_status.get(g["name"], False))
        self.rounded_panel(750, 78, 1250, 110, PANEL_RADIUS, DARK_GREY, GREY, 1)
        self.text(1000, 94, f"{installed} OF {len(GAMES)} GAMES INSTALLED", LIGHT_GREY, 12, "center", True)

        # --- left list ---
        items = fp["items"]
        if not items:
            empty = {
                "list": ("NO EXTRA FOLDERS YET", "CHOOSE SCAN A FOLDER TO SEARCH A DRIVE OR GAMES FOLDER"),
                "browse": ("NO SUB FOLDERS HERE", "CHOOSE SCAN THIS FOLDER, OR GO TO THE PARENT FOLDER"),
                "scan": ("SEARCHING…", "GAMES APPEAR HERE AS THEY ARE FOUND"),
                "assign": ("NO GAMES", ""),
                "pickgame": ("NO GAMES", ""),
            }[mode]
            self.rounded_panel(30, 140, 730, 214, PANEL_RADIUS, DARK_GREY, GREY, 1)
            self.text(380, 161, empty[0], LIGHT_GREY, 14, "center", True)
            self.text(380, 192, empty[1], GREEN, 11, "center")
        for row in range(self.FP_ROWS):
            index = fp["scroll"] + row
            if index >= len(items):
                break
            item = items[index]
            top = 140 + row * 50
            selected = list_focus and index == fp["sel"]
            marked = (not list_focus) and index == fp["sel"] and mode in ("list", "browse", "assign", "pickgame")
            hovered = hover == ("row", index)
            left = self._fp_row_panel(index, top, selected, hovered)
            if marked:
                self.line(30, top + 4, 30, top + 38, GREEN, 3)
            name_colour = BRIGHT_GREEN if selected else (WHITE if hovered else LIGHT_GREY)
            text_width = 730 - left - 60

            if mode in ("list", "scan") and item.get("path"):
                self.text(left + 16, top + 14, self._fit_text(item["label"], 12, text_width, True),
                          name_colour, 12, "w", True)
                self.text(left + 16, top + 31, self._fit_text(item["path"], 9, text_width, keep_end=True),
                          GREEN if selected else GREY, 9, "w")
                ok = item.get("ok", True)
                self.text(716, top + 21, "✓" if ok else "!", BRIGHT_GREEN if ok else LIGHT_GREY,
                          16, "center", selected)
            elif mode == "browse":
                if item.get("exe"):
                    label = "◆  " + item["label"]
                    colour = name_colour if selected else (BRIGHT_GREEN if item.get("known") else GREEN)
                else:
                    label = item["label"] if item.get("up") else "▸  " + item["label"]
                    colour = name_colour
                self.text(left + 16, top + 21, self._fit_text(label, 15, text_width, selected),
                          colour, 15, "w", selected)
            else:  # assign
                self.text(left + 16, top + 21, self._fit_text(item["label"], 15, text_width, selected),
                          name_colour, 15, "w", selected)
                ok = item.get("installed", False)
                self.text(716, top + 21, "✓" if ok else "?", BRIGHT_GREEN if ok else GREY,
                          16, "center", selected)

        if fp["scroll"] > 0:
            self.text(380, 128, "▲", BRIGHT_GREEN, 15, "center", True)
        if fp["scroll"] + self.FP_ROWS < len(items):
            self.text(380, 455, "▼", BRIGHT_GREEN, 15, "center", True)

        # --- right action column ---
        buttons = self._fp_buttons()
        for index, (label, _callback, enabled) in enumerate(buttons):
            top = 140 + index * 50
            selected = (not list_focus) and index == fp["btn"]
            hovered = hover == ("btn", index) and enabled
            if not enabled:
                fill, outline, colour, width = INFO_BG, DARK_GREY, GREY, 1
            elif selected:
                fill, outline, colour, width = DARK_GREEN, BRIGHT_GREEN, BRIGHT_GREEN, 2
            else:
                fill, outline, colour, width = DARK_GREY, (LIGHT_GREY if hovered else GREY), \
                    (WHITE if hovered else LIGHT_GREY), 1
            self.rounded_panel(750, top, 1250, top + 42, PANEL_RADIUS, fill, outline, width)
            if selected:
                self.text(772, top + 21, "▶", BRIGHT_GREEN, 12, "center", True)
            self.text(1000, top + 21, label, colour, 14, "center", selected)

        # Artwork for the game this page is about, under the buttons.
        art_top = 140 + len(buttons) * 50 + 8
        art_game = None
        if items and mode in ("list", "scan", "assign", "pickgame"):
            art_game = items[fp["sel"]].get("game")
        if art_game is None and fp.get("exe_for"):
            art_game = next((g for g in GAMES if g["name"] == fp["exe_for"]), None)
        if art_game is None:
            art_game = self.current_game()
        if art_game is not None and 610 - art_top > 80:
            self._draw_art_in(art_game["image"], 750, art_top, 500, 610 - art_top)

        # --- info panel (same place and style as the game info panel) ---
        self.rounded_panel(30, 490, 730, 610, PANEL_RADIUS, INFO_BG, GREY, 1)
        message = fp["message"]
        if mode == "list":
            if items:
                item = items[fp["sel"]]
                self.text(48, 510, self._fit_text(item["label"], 18, 660, True), BRIGHT_GREEN, 18, "w", True)
                self.text(48, 540, self._fit_text(item["path"], 12, 660, keep_end=True), WHITE, 12)
                kind = {
                    "library": "STEAM LIBRARY — EVERY GAME IN IT IS DETECTED",
                    "exe": "CHOSEN EXE — ALWAYS USED TO LAUNCH THIS GAME",
                }.get(item["kind"], "GAME FOLDER — LAUNCHES THROUGH STEAM IF STEAM HAS IT, OTHERWISE FROM ITS .EXE")
                missing = "FILE NOT FOUND" if item["kind"] == "exe" else "FOLDER NOT FOUND"
                self.text(48, 565, kind if item["ok"] else missing, GREY, 10)
            else:
                self.text(48, 510, "GAME FOLDERS", BRIGHT_GREEN, 18, "w", True)
                self.text(48, 540, "Steam's own libraries are always checked. Scan a drive or games", WHITE, 12)
                self.text(48, 562, "folder to find Metal Gear games and Steam libraries anywhere else.", WHITE, 12)
        elif mode == "browse":
            path = fp["browse_path"]
            self.text(48, 510, "CURRENT FOLDER", BRIGHT_GREEN, 18, "w", True)
            self.text(48, 540, self._fit_text(path or "THIS PC — CHOOSE A DRIVE", 12, 660, keep_end=True), WHITE, 12)
            if fp.get("exe_for"):
                self.text(48, 565, "Pick the game's .exe (◆). Known names for this game are listed first.", GREY, 10)
            else:
                self.text(48, 565, "SCAN THIS FOLDER searches it and every sub folder.", GREY, 10)
        elif mode == "scan":
            state = self._scan_state or {}
            self.text(48, 510, f"SCANNING… {state.get('folders', 0)} FOLDERS", BRIGHT_GREEN, 18, "w", True)
            self.text(48, 540, self._fit_text(state.get("current", ""), 11, 660, keep_end=True), WHITE, 11)
            self.text(48, 565, "Looking for game executables and Steam libraries.", GREY, 10)
        elif mode == "pickgame":
            self.text(48, 510, "CHOOSE GAME .EXE", BRIGHT_GREEN, 18, "w", True)
            self.text(48, 540, "Point a game at any .exe, in any folder or Wine prefix.", WHITE, 12)
            self.text(48, 565, "A chosen .exe is always used to launch that game.", GREY, 10)
        elif mode == "assign":
            self.text(48, 510, "ASSIGN FOLDER", BRIGHT_GREEN, 18, "w", True)
            self.text(48, 540, self._fit_text(fp["assign_path"] or "", 12, 660, keep_end=True), WHITE, 12)
            self.text(48, 565, "Choose the game installed in this folder, or cancel.", GREY, 10)
        if message:
            self.text(48, 590, self._fit_text(message, 11, 660), GREEN, 11, "w", True)

    def _after_folder_change(self, message):
        current = self.current_game()
        self._save_settings()
        self.refresh_install_status()
        if self.fp is not None:
            self.fp["message"] = message
            if self.fp["mode"] == "list":
                self._fp_reload_items()
        self._apply_game_list_change(current["name"] if current else None)

    def _rescan_installs(self):
        self._after_folder_change("RESCANNED STEAM LIBRARIES AND FOLDERS")

    @staticmethod
    def _scan_worker(root, state):
        """Walk root and every sub folder (runs on a background thread).

        Records Steam libraries (folders holding "steamapps") and folders
        holding a known game executable. Never touches Tk.
        """
        exe_to_games = {}
        for name, exes in GAME_EXECUTABLES.items():
            for exe in exes:
                exe_to_games.setdefault(exe.lower(), []).append(name)

        ancestor = Launcher._resolve_steam_library(root)
        if ancestor is not None:
            state["libraries"].append(ancestor)

        def on_error(_error):
            state["errors"] += 1

        # followlinks=False: Wine prefixes link drive letters back to "/".
        for dirpath, dirnames, filenames in os.walk(root, onerror=on_error):
            if state["cancel"]:
                break
            state["folders"] += 1
            state["current"] = dirpath

            for d in dirnames:
                if d.lower() == "steamapps":
                    state["libraries"].append(dirpath)
                    break

            for filename in filenames:
                for game_name in exe_to_games.get(filename.lower(), ()):
                    state["found"].setdefault(game_name, []).append(dirpath)

            dirnames[:] = [d for d in dirnames if d.lower() not in SCAN_SKIP_DIRS]
        state["done"] = True

    def _start_scan(self, root):
        state = {
            "root": root, "cancel": False, "done": False,
            "folders": 0, "errors": 0, "current": root,
            "libraries": [], "found": {},
        }
        self._scan_state = state
        if self.fp is not None:
            self._fp_set_mode("scan", "buttons", "")
        threading.Thread(target=self._scan_worker, args=(root, state), daemon=True).start()
        self.root.after(150, self._poll_scan)

    def _cancel_scan(self):
        state = self._scan_state
        if state is not None:
            state["cancel"] = True

    def _poll_scan(self):
        state = self._scan_state
        if state is None:
            return
        if not state["done"]:
            if self.page == "folders" and self.fp is not None and self.fp["mode"] == "scan":
                self._fp_reload_items()
                self.request_draw()
            self.root.after(150, self._poll_scan)
            return
        self._scan_state = None
        self._finish_scan(state)

    def _finish_scan(self, state):
        def norm(p):
            return os.path.normcase(os.path.normpath(p))

        known_libs = {norm(p) for p in self.custom_library_dirs}
        steam_roots = {norm(p) for p in self._steam_roots()}
        added_libs = 0
        for lib in state["libraries"]:
            key = norm(lib)
            if key in known_libs or key in steam_roots:
                continue
            known_libs.add(key)
            self.custom_library_dirs.append(lib)
            added_libs += 1

        # Re-check Steam first so copies inside a Steam library launch
        # through Steam rather than from their executable.
        self.refresh_install_status()
        assigned = []
        for game in GAMES:
            name = game["name"]
            folders = state["found"].get(name)
            if not folders:
                continue
            current = self.custom_game_dirs.get(name)
            if current and os.path.isdir(current):
                continue  # keep the folder the user already has
            if self.steam_installed.get(name):
                continue  # Steam already knows this one
            self.custom_game_dirs[name] = sorted(folders, key=len)[0]
            assigned.append(name)

        found_names = [g["name"] for g in GAMES if g["name"] in state["found"]]
        prefix = "SCAN CANCELLED" if state["cancel"] else f"SCANNED {state['folders']} FOLDERS"
        nothing = not found_names and not added_libs

        if self.fp is not None:
            self.fp["mode"] = "list"
            self.fp["focus"] = "buttons"
            self.fp["btn"] = 0
        if nothing:
            self._after_folder_change(prefix + " — NO GAMES FOUND")
            if not state["cancel"] and self.fp is not None:
                # Nothing recognised: offer to assign the folder by hand.
                self.fp["assign_path"] = state["root"]
                self._fp_set_mode("assign", "list", "NO GAMES FOUND — PICK ONE TO ASSIGN, OR CANCEL")
            return

        parts = [prefix]
        if found_names:
            parts.append(
                f"{len(found_names)} GAME" + ("S" if len(found_names) != 1 else "")
                + f" FOUND ({len(assigned)} NEW)"
            )
        if added_libs:
            parts.append(f"{added_libs} STEAM LIBRAR" + ("IES" if added_libs != 1 else "Y") + " ADDED")
        self._after_folder_change(" — ".join(parts))

    # ------------------------------------------------------------
    # IMAGE LOADING - TKINTER ONLY
    # ------------------------------------------------------------

    def load_images(self):
        # Main artwork files live beside this launcher.
        for game in GAMES:
            filename = game["image"]
            path = os.path.join(BASE_DIR, filename)
            if not os.path.isfile(path):
                # Also accept artwork from backgrounds/ if the root copy
                # is not present.
                path = os.path.join(BACKGROUND_DIR, filename)

            if os.path.isfile(path):
                try:
                    # Keep a Pillow copy for high-quality, aspect-ratio-correct
                    # scaling when the Windows/Steam Deck window is resized.
                    with Image.open(path) as loaded:
                        self.art_images[filename] = loaded.convert("RGB").copy()
                    self.images[filename] = tk.PhotoImage(file=path)
                except Exception as error:
                    print("Could not load artwork", filename, ":", error)

        # Backgrounds are loaded with Pillow so blur, brightness and high-quality
        # scaling can be applied without requiring any user installation.
        if not os.path.isdir(BACKGROUND_DIR):
            return

        for filename in os.listdir(BACKGROUND_DIR):
            if not filename.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")):
                continue
            path = os.path.join(BACKGROUND_DIR, filename)
            try:
                with Image.open(path) as loaded:
                    self.background_images[filename] = loaded.convert("RGB").copy()
            except Exception as error:
                print("Could not load background", filename, ":", error)

    def preload_backgrounds(self):
        """Prepare every game background once during startup.

        Expensive blur/resize work is deliberately done at launch so changing
        the highlighted game never processes an image during scrolling.
        """
        self.background_cache.clear()
        self.background_cache_order.clear()
        for filename, image in self.background_images.items():
            self._prepare_background(image, filename)

    def load_selected_background(self):
        game = self.current_game()
        if not game:
            self.active_background = None
            return

        filename = game["image"]
        image = self.background_images.get(filename)
        if image is None:
            # Fall back to the clean artwork if no dedicated background exists.
            image = self.images.get(filename)

        self.active_background = image
        self.background_photo = None
        self.background_canvas_id = None

        # Reuse processed backgrounds while scrolling so blur/resize work
        # does not happen again every time the selection changes.
        if image is not None:
            self._prepare_background(image, filename)
            if self.background_processed is not None:
                iw, ih = self.background_processed.size
                view_w = BASE_WIDTH * BACKGROUND_RENDER_SCALE
                view_h = BASE_HEIGHT * BACKGROUND_RENDER_SCALE
                max_x = max(0, iw - view_w)
                max_y = max(0, ih - view_h)
                self.background_x = max_x / (2.0 * BACKGROUND_RENDER_SCALE)
                self.background_y = max_y / (2.0 * BACKGROUND_RENDER_SCALE)

            # Pick a genuinely random 2-D travel vector. The 1.35x background
            # scale above guarantees usable horizontal AND vertical travel,
            # so diagonal movement is visible instead of collapsing to a
            # mostly vertical pan on 16:9 artwork.
            angle = random.uniform(0.0, 2.0 * math.pi)
            speed = random.uniform(BACKGROUND_SPEED_MIN, BACKGROUND_SPEED_MAX)
            self.background_dx = math.cos(angle) * speed
            self.background_dy = math.sin(angle) * speed

            # Avoid an almost perfectly vertical/horizontal start so the
            # launcher normally begins with a diagonal camera movement.
            if abs(self.background_dx) < speed * 0.18:
                self.background_dx = math.copysign(speed * 0.18, self.background_dx or 1.0)
            if abs(self.background_dy) < speed * 0.18:
                self.background_dy = math.copysign(speed * 0.18, self.background_dy or 1.0)
            self.background_last_time = None

    def _prepare_background(self, image, cache_key=None):
        """Create one high-quality, blurred/darkened background image.

        The image is made larger than the viewport so the camera can move
        continuously. Rendering at BACKGROUND_RENDER_SCALE gives the camera
        finer-than-one-pixel movement after downsampling to the UI size.
        """
        if image is None:
            self.background_processed = None
            return

        if cache_key is None:
            cache_key = str(id(image))
        if cache_key in self.background_cache:
            self.background_processed = self.background_cache[cache_key]
            if cache_key in self.background_cache_order:
                self.background_cache_order.remove(cache_key)
            self.background_cache_order.append(cache_key)
            return

        target_w = int(BASE_WIDTH * BACKGROUND_SCALE * BACKGROUND_RENDER_SCALE)
        target_h = int(BASE_HEIGHT * BACKGROUND_SCALE * BACKGROUND_RENDER_SCALE)
        iw, ih = image.size
        cover = max(target_w / iw, target_h / ih)
        new_size = (max(1, int(iw * cover + 0.5)), max(1, int(ih * cover + 0.5)))
        processed = image.resize(new_size, Image.Resampling.LANCZOS)

        if BACKGROUND_BLUR > 0:
            processed = processed.filter(ImageFilter.GaussianBlur(BACKGROUND_BLUR * BACKGROUND_RENDER_SCALE))

        if BACKGROUND_DARKNESS > 0:
            brightness = max(0.0, min(1.0, 1.0 - BACKGROUND_DARKNESS))
            processed = ImageEnhance.Brightness(processed).enhance(brightness)

        self.background_processed = processed
        self.background_cache[cache_key] = processed
        if cache_key not in self.background_cache_order:
            self.background_cache_order.append(cache_key)
        # Keep all game backgrounds resident.

    def image_fit(self, image, max_width, max_height, cache_key):
        """Resize a Tkinter image for the fixed UI artwork panel."""
        if image is None:
            return None

        iw = image.width()
        ih = image.height()
        if iw <= 0 or ih <= 0:
            return None

        scale = min(max_width / iw, max_height / ih)
        if 0.90 <= scale <= 1.10:
            return image

        if scale < 1:
            factor = max(1, int(round(1 / scale)))
            key = (cache_key, "sub", factor)
            if key not in self.display_images:
                self.display_images[key] = image.subsample(factor, factor)
            return self.display_images[key]

        factor = max(1, int(round(scale)))
        key = (cache_key, "zoom", factor)
        if key not in self.display_images:
            self.display_images[key] = image.zoom(factor, factor)
        return self.display_images[key]

    # ------------------------------------------------------------
    # COORDINATES / RENDER HELPERS
    # ------------------------------------------------------------

    def to_base(self, x, y):
        # Stretch the complete 1280x720 layout to the actual window size so
        # every panel, line and control uses the full available screen.
        width = max(1, self.canvas.winfo_width())
        height = max(1, self.canvas.winfo_height())
        return (x * BASE_WIDTH / width, y * BASE_HEIGHT / height)

    def canvas_point(self, x, y):
        width = max(1, self.canvas.winfo_width())
        height = max(1, self.canvas.winfo_height())
        return x * width / BASE_WIDTH, y * height / BASE_HEIGHT

    def rounded_panel(self, x1, y1, x2, y2, radius, fill, outline, width=1):
        x1c, y1c = self.canvas_point(x1, y1)
        x2c, y2c = self.canvas_point(x2, y2)
        scale_x = self.canvas.winfo_width() / BASE_WIDTH
        scale_y = self.canvas.winfo_height() / BASE_HEIGHT
        scale = (scale_x + scale_y) / 2.0
        r = max(1, radius * scale)
        line_width = max(1, int(round(width * scale)))
        tag = "ui"

        self.canvas.create_rectangle(x1c + r, y1c, x2c - r, y2c, fill=fill, outline="", tags=tag)
        self.canvas.create_rectangle(x1c, y1c + r, x2c, y2c - r, fill=fill, outline="", tags=tag)

        boxes = [
            (x1c, y1c, x1c + 2 * r, y1c + 2 * r, 90),
            (x2c - 2 * r, y1c, x2c, y1c + 2 * r, 0),
            (x1c, y2c - 2 * r, x1c + 2 * r, y2c, 180),
            (x2c - 2 * r, y2c - 2 * r, x2c, y2c, 270),
        ]
        for bx1, by1, bx2, by2, start_angle in boxes:
            self.canvas.create_arc(bx1, by1, bx2, by2, start=start_angle, extent=90, fill=fill, outline="", tags=tag)

        if outline:
            self.canvas.create_line(x1c + r, y1c, x2c - r, y1c, fill=outline, width=line_width, tags=tag)
            self.canvas.create_line(x1c + r, y2c, x2c - r, y2c, fill=outline, width=line_width, tags=tag)
            self.canvas.create_line(x1c, y1c + r, x1c, y2c - r, fill=outline, width=line_width, tags=tag)
            self.canvas.create_line(x2c, y1c + r, x2c, y2c - r, fill=outline, width=line_width, tags=tag)
            for bx1, by1, bx2, by2, start_angle in boxes:
                self.canvas.create_arc(bx1, by1, bx2, by2, start=start_angle, extent=90, style="arc", outline=outline, width=line_width, tags=tag)

    def text(self, x, y, value, fill=WHITE, size=15, anchor="w", bold=False):
        sx, sy = self.canvas_point(x, y)
        width = max(1, self.canvas.winfo_width())
        height = max(1, self.canvas.winfo_height())
        scale_x = width / BASE_WIDTH
        scale_y = height / BASE_HEIGHT
        scale = (scale_x + scale_y) / 2.0
        font_size = max(1, int(round(size * scale)))
        self.canvas.create_text(
            sx,
            sy,
            text=value,
            fill=fill,
            font=("DejaVu Sans", font_size, "bold" if bold else "normal"),
            anchor=anchor,
            tags="ui",
        )

    def line(self, x1, y1, x2, y2, fill, width=1):
        sx1, sy1 = self.canvas_point(x1, y1)
        sx2, sy2 = self.canvas_point(x2, y2)
        scale_x = self.canvas.winfo_width() / BASE_WIDTH
        scale_y = self.canvas.winfo_height() / BASE_HEIGHT
        scale = (scale_x + scale_y) / 2.0
        self.canvas.create_line(
            sx1,
            sy1,
            sx2,
            sy2,
            fill=fill,
            width=max(1, int(round(width * scale))),
            tags="ui",
        )

    # ------------------------------------------------------------
    # BACKGROUND
    # ------------------------------------------------------------

    def preload_display_caches(self):
        """Build all display PhotoImage caches during startup.

        The launcher can later switch games in fullscreen without having to
        resize Pillow images or construct ImageTk.PhotoImage objects inside
        the controller event that changed the selection.
        """
        sizes = {(BASE_WIDTH, BASE_HEIGHT)}
        try:
            screen_w = int(self.root.winfo_screenwidth())
            screen_h = int(self.root.winfo_screenheight())
            if screen_w > 0 and screen_h > 0:
                sizes.add((screen_w, screen_h))
        except Exception:
            pass

        # Background display cache for every preprocessed game background.
        for width, height in sizes:
            scale_x = width / BASE_WIDTH
            scale_y = height / BASE_HEIGHT
            for image in self.background_cache.values():
                key = (id(image), round(scale_x, 4), round(scale_y, 4))
                if key in self.background_display_cache:
                    continue
                target_w = max(1, int(round(image.width * scale_x)))
                target_h = max(1, int(round(image.height * scale_y)))
                if target_w != image.width or target_h != image.height:
                    display = image.resize((target_w, target_h), Image.Resampling.LANCZOS)
                else:
                    display = image
                self.background_display_cache[key] = ImageTk.PhotoImage(display)

            # Right-hand artwork cache for every game at this window size.
            target_w = max(1, int(round(500 * scale_x)))
            target_h = max(1, int(round(470 * scale_y)))
            for filename, image in self.art_images.items():
                key = (filename, target_w, target_h)
                if key in self.art_display_cache:
                    continue
                iw, ih = image.size
                scale = min(target_w / iw, target_h / ih)
                out_w = max(1, int(round(iw * scale)))
                out_h = max(1, int(round(ih * scale)))
                resized = image.resize((out_w, out_h), Image.Resampling.LANCZOS)
                self.art_display_cache[key] = ImageTk.PhotoImage(resized)

    def _background_photo_for_current_window(self):
        image = self.background_processed
        if image is None:
            return None
        width = max(1, self.canvas.winfo_width())
        height = max(1, self.canvas.winfo_height())
        scale_x = width / BASE_WIDTH
        scale_y = height / BASE_HEIGHT
        key = (id(image), round(scale_x, 4), round(scale_y, 4))
        cached = self.background_display_cache.get(key)
        if cached is not None:
            return cached
        target_w = max(1, int(round(image.width * scale_x)))
        target_h = max(1, int(round(image.height * scale_y)))
        if target_w != image.width or target_h != image.height:
            display = image.resize((target_w, target_h), Image.Resampling.LANCZOS)
        else:
            display = image
        photo = ImageTk.PhotoImage(display)
        self.background_display_cache[key] = photo
        self.background_display_scale = (scale_x, scale_y)
        return photo

    def draw_background(self):
        image = self.background_processed
        if image is None:
            sx, sy = self.canvas_point(BASE_WIDTH / 2, BASE_HEIGHT / 2)
            width = max(1, self.canvas.winfo_width())
            height = max(1, self.canvas.winfo_height())
            scale = min(width / BASE_WIDTH, height / BASE_HEIGHT)
            self.canvas.create_text(sx, sy, text="?", fill=BRIGHT_GREEN,
                font=("DejaVu Sans", max(1, int(round(120 * scale))), "bold"),
                anchor="center", tags="background")
            self.background_photo = None
            self.background_canvas_id = None
            return

        render = BACKGROUND_RENDER_SCALE
        view_w = BASE_WIDTH * render
        view_h = BASE_HEIGHT * render
        max_x = max(0, image.width - view_w)
        max_y = max(0, image.height - view_h)
        x = max(0.0, min(max_x / render, self.background_x))
        y = max(0.0, min(max_y / render, self.background_y))

        width = max(1, self.canvas.winfo_width())
        height = max(1, self.canvas.winfo_height())
        scale_x = width / BASE_WIDTH
        scale_y = height / BASE_HEIGHT
        self.background_photo = self._background_photo_for_current_window()
        if self.background_photo is None:
            return
        px = -x * scale_x
        py = -y * scale_y
        if self.background_canvas_id is not None:
            try:
                self.canvas.itemconfig(self.background_canvas_id, image=self.background_photo)
                self.canvas.coords(self.background_canvas_id, px, py)
                return
            except tk.TclError:
                self.background_canvas_id = None
        self.background_canvas_id = self.canvas.create_image(
            px, py, image=self.background_photo, anchor="nw", tags="background")

    def update_background_frame(self):
        # Animation updates only the background image. Redrawing every UI
        # element on every frame caused visible stalls while scrolling.
        if self.background_processed is None:
            return
        self.draw_background()

    # ------------------------------------------------------------
    # PANELS / UI
    # ------------------------------------------------------------

    def draw_filters(self):
        rects = [
            (30, 78, 120, 110),
            (126, 78, 226, 110),
            (232, 78, 332, 110),
            (338, 78, 438, 110),
        ]

        for index, label in enumerate(self.filter_names):
            x1, y1, x2, y2 = rects[index]
            active = index == self.filter_index
            self.rounded_panel(
                x1,
                y1,
                x2,
                y2,
                PANEL_RADIUS,
                DARK_GREEN if active else DARK_GREY,
                BRIGHT_GREEN if active else GREY,
                2 if active else 1,
            )
            self.text(
                (x1 + x2) / 2,
                94,
                label,
                BRIGHT_GREEN if active else LIGHT_GREY,
                13,
                "center",
                True,
            )

        self.rounded_panel(
            470,
            78,
            730,
            110,
            PANEL_RADIUS,
            DARK_GREY,
            BRIGHT_GREEN,
            2,
        )
        self.text(
            600,
            94,
            self.sort_modes[self.sort_index],
            BRIGHT_GREEN,
            13,
            "center",
            True,
        )

        # Option buttons (top right, above the artwork panel).
        x1, y1, x2, y2 = HIDE_BUTTON_RECT
        on = self.hide_uninstalled
        self.rounded_panel(
            x1, y1, x2, y2, PANEL_RADIUS,
            DARK_GREEN if on else DARK_GREY,
            BRIGHT_GREEN if on else GREY,
            2 if on else 1,
        )
        self.text(
            (x1 + x2) / 2, 94,
            "HIDE UNINSTALLED: " + ("ON" if on else "OFF"),
            BRIGHT_GREEN if on else LIGHT_GREY,
            12, "center", True,
        )

        x1, y1, x2, y2 = FOLDERS_BUTTON_RECT
        self.rounded_panel(x1, y1, x2, y2, PANEL_RADIUS, DARK_GREY, GREY, 1)
        self.text((x1 + x2) / 2, 94, "GAME FOLDERS", LIGHT_GREY, 12, "center", True)

    def draw_game_list(self):
        if not self.games:
            hint = self.hide_uninstalled
            self.rounded_panel(30, 140, 730, 214 if hint else 182, PANEL_RADIUS, DARK_GREY, GREY, 1)
            message = "NO INSTALLED GAMES FOUND" if hint else "NO GAMES"
            self.text(380, 161, message, LIGHT_GREY, 14, "center", True)
            if hint:
                self.text(380, 192, "PRESS H TO SHOW ALL, OR CTRL+O TO SCAN FOR GAMES",
                          GREEN, 11, "center")
            return
        start = self.scroll_offset
        end = min(len(self.games), start + self.visible_rows)

        for list_index in range(start, end):
            visible_index = list_index - self.scroll_offset
            game = self.games[list_index]
            top = 140 + visible_index * 50
            selected = list_index == self.selected
            hovered = list_index == self.hover_index

            left = 70 if selected else 30
            right = 730
            fill = DARK_GREEN if selected else DARK_GREY
            outline = BRIGHT_GREEN if selected else (
                LIGHT_GREY if hovered else GREY
            )
            border_width = 2 if selected else 1

            self.rounded_panel(
                left,
                top,
                right,
                top + 42,
                PANEL_RADIUS,
                fill,
                outline,
                border_width,
            )

            if selected:
                self.line(
                    left - 16,
                    top,
                    left - 16,
                    top + 42,
                    BRIGHT_GREEN,
                    3,
                )

            self.text(
                left + 16,
                top + 21,
                game["name"],
                BRIGHT_GREEN if selected else (
                    WHITE if hovered else LIGHT_GREY
                ),
                15,
                "w",
                selected,
            )

            # Installation indicator: tick when the Steam app is detected,
            # question mark when it is not detected.  Ghost Babel has no
            # standalone Steam app, so it remains '?'.
            installed = self.install_status.get(game["name"], False)
            status_symbol = "✓" if installed else "?"
            status_colour = BRIGHT_GREEN if installed else GREY
            self.text(
                right - 14,
                top + 21,
                status_symbol,
                status_colour,
                16,
                "center",
                selected,
            )

    def draw_scroll_arrows(self):
        if self.scroll_offset > 0:
            self.text(380, 128, "▲", BRIGHT_GREEN, 15, "center", True)

        if self.scroll_offset + self.visible_rows < len(self.games):
            self.text(380, 620, "▼", BRIGHT_GREEN, 15, "center", True)

    def draw_info(self):
        panel_x1, panel_y1, panel_x2, panel_y2 = 30, 490, 730, 610
        self.rounded_panel(
            panel_x1,
            panel_y1,
            panel_x2,
            panel_y2,
            PANEL_RADIUS,
            INFO_BG,
            GREY,
            1,
        )

        game = self.current_game()
        if game is None:
            return

        self.text(48, 510, game["name"], BRIGHT_GREEN, 20, "w", True)
        self.text(48, 540, game["description"], WHITE, 14)

        self.text(48, 565, "OPERATIVE", GREY, 10)
        self.text(135, 565, game["operative"], LIGHT_GREY, 11)

        self.text(48, 588, "LOCATION", GREY, 10)
        self.text(135, 588, game["location"], LIGHT_GREY, 11)

    def draw_right_artwork(self):
        game = self.current_game()
        if game is None:
            return

        filename = game["image"]
        image = self.art_images.get(filename)
        if image is None:
            self.text(1000, 370, "NO ARTWORK", GREY, 16, "center")
            return

        panel_x = 750
        panel_y = 140
        panel_w = 500
        panel_h = 470

        # Scale to the actual fullscreen panel size while preserving the
        # original artwork aspect ratio. The image remains static and sharp.
        canvas_w = max(1, self.canvas.winfo_width())
        canvas_h = max(1, self.canvas.winfo_height())
        sx = canvas_w / BASE_WIDTH
        sy = canvas_h / BASE_HEIGHT
        target_w = max(1, int(round(panel_w * sx)))
        target_h = max(1, int(round(panel_h * sy)))
        key = (filename, target_w, target_h)
        shown = self.art_display_cache.get(key)
        if shown is None:
            iw, ih = image.size
            scale = min(target_w / iw, target_h / ih)
            out_w = max(1, int(round(iw * scale)))
            out_h = max(1, int(round(ih * scale)))
            resized = image.resize((out_w, out_h), Image.Resampling.LANCZOS)
            shown = ImageTk.PhotoImage(resized)
            self.art_display_cache[key] = shown

        x = panel_x + (panel_w - (shown.width() / sx)) / 2
        y = panel_y + (panel_h - (shown.height() / sy)) / 2
        px, py = self.canvas_point(x, y)
        self.canvas.create_image(px, py, image=shown, anchor="nw", tags="ui")

    def draw_scanlines(self):
        # Original MGS-style scanline pattern:
        # thin, solid horizontal lines every 4 base pixels.
        # Opacity and darkness alter the line colour without changing the
        # original line spacing, thickness, or style.
        opacity = max(0.0, min(1.0, float(SCANLINE_OPACITY)))
        darkness = max(0.0, min(1.0, float(SCANLINE_DARKNESS)))
        if opacity <= 0.0:
            return

        # Original scanline colour.
        base_r, base_g, base_b = (0x17, 0x20, 0x1B)

        # Darkness moves the original colour toward black.
        r = base_r * (1.0 - darkness)
        g = base_g * (1.0 - darkness)
        b = base_b * (1.0 - darkness)

        # Opacity controls how visible the line is while retaining the
        # original solid-line appearance (no stipple/pixel pattern).
        r *= opacity
        g *= opacity
        b *= opacity

        line_color = f"#{int(r):02X}{int(g):02X}{int(b):02X}"
        scale = (self.canvas.winfo_width() / BASE_WIDTH + self.canvas.winfo_height() / BASE_HEIGHT) / 2.0

        for y in range(0, BASE_HEIGHT, 4):
            sx1, sy1 = self.canvas_point(0, y)
            sx2, sy2 = self.canvas_point(BASE_WIDTH, y)
            self.canvas.create_line(
                sx1, sy1, sx2, sy2,
                fill=line_color,
                width=max(1, int(round(scale))),
                tags="scanlines"
            )

    def draw_header(self):
        # Full-width black header.  Centre the two titles as one group and
        # calculate their positions from the actual fullscreen font widths.
        x1, y1 = self.canvas_point(0, 0)
        x2, y2 = self.canvas_point(BASE_WIDTH, 65)
        self.canvas.create_rectangle(x1, y1, x2, y2, fill=BLACK, outline="", tags="ui")

        width = max(1, self.canvas.winfo_width())
        height = max(1, self.canvas.winfo_height())
        scale_y = height / BASE_HEIGHT
        metal_px = max(1, int(round(TITLE_METAL_GEAR_SIZE * scale_y)))
        master_px = max(1, int(round(TITLE_MASTER_LAUNCHER_SIZE * scale_y)))
        metal_font = tkfont.Font(family="DejaVu Sans", size=metal_px, weight="bold")
        master_font = tkfont.Font(family="DejaVu Sans", size=master_px, weight="bold")
        metal_w_px = metal_font.measure("METAL GEAR")
        master_w_px = master_font.measure("MASTER LAUNCHER")
        gap_px = max(1, int(round(TITLE_GROUP_GAP * width / BASE_WIDTH)))
        group_w_px = metal_w_px + gap_px + master_w_px
        left_px = (width - group_w_px) / 2.0
        metal_center_px = left_px + metal_w_px / 2.0
        master_center_px = left_px + metal_w_px + gap_px + master_w_px / 2.0
        y_px = self.canvas_point(0, 32.5)[1]

        self.canvas.create_text(metal_center_px, y_px, text="METAL GEAR", fill=BRIGHT_GREEN,
                                font=("DejaVu Sans", metal_px, "bold"), anchor="center", tags="ui")
        self.canvas.create_text(master_center_px, y_px, text="MASTER LAUNCHER", fill=BRIGHT_GREEN,
                                font=("DejaVu Sans", master_px, "bold"), anchor="center", tags="ui")
        self.line(0, 65, BASE_WIDTH, 65, BLACK, 2)

    def draw_footer(self):
        # Full-width footer that scales to the actual window/screen.
        x1, y1 = self.canvas_point(0, 635)
        x2, y2 = self.canvas_point(BASE_WIDTH, BASE_HEIGHT)
        self.canvas.create_rectangle(x1, y1, x2, y2, fill=BLACK, outline="", tags="ui")
        self.line(0, 635, BASE_WIDTH, 635, BLACK, 2)
        if self.page == "folders":
            if self.input_mode == "CONTROLLER":
                controls = "D-PAD: MOVE   A: SELECT   BACK: GO BACK   LB: PARENT FOLDER   RB: SWITCH COLUMN   START: SCAN"
            else:
                controls = ("UP/DOWN: MOVE   LEFT/RIGHT: LIST / ACTIONS   ENTER: SELECT   BACKSPACE: PARENT FOLDER"
                            "   S: SCAN   DEL: REMOVE   ESC: BACK")
        elif self.input_mode == "CONTROLLER":
            controls = "D-PAD UP/DOWN: SELECT   D-PAD LEFT/RIGHT: FILTER   A: LAUNCH   LB/RB: FILTER   START: SORT   Y: HIDE UNINSTALLED"
        else:
            controls = "UP/DOWN: SELECT   LEFT/RIGHT: FILTER   ENTER: LAUNCH   TAB: SORT   H: HIDE UNINSTALLED   E: SET GAME EXE   CTRL+O: GAME FOLDERS"
        self.text(
            BASE_WIDTH / 2,
            653,
            controls,
            BRIGHT_GREEN,
            9,
            "center",
        )
        self.text(
            BASE_WIDTH / 2,
            690,
            self._controller_status_text() + "   |   CTRL+I: IMPORT CONTROLLER   |   F11: FULLSCREEN   |   ESC: EXIT",
            LIGHT_GREY if self.controller_connected else GREY,
            9,
            "center",
        )

    def request_draw(self):
        """Coalesce selection redraws onto Tkinter's idle queue.

        This prevents rapid controller navigation from forcing several full
        fullscreen canvas redraws back-to-back in the same event burst.
        """
        if self._draw_pending:
            return
        self._draw_pending = True

        def _redraw():
            self._draw_pending = False
            try:
                if self.root.winfo_exists():
                    self.draw()
            except tk.TclError:
                pass

        self.root.after_idle(_redraw)

    def draw(self):
        # Keep the expensive background image and scanlines alive while the
        # user scrolls. Only the UI layer is rebuilt, avoiding a large canvas
        # image teardown/recreate on every selection change.
        self.canvas.delete("ui")

        width = max(1, self.canvas.winfo_width())
        height = max(1, self.canvas.winfo_height())
        if not hasattr(self, "background_base_id") or self.background_base_id is None:
            self.background_base_id = self.canvas.create_rectangle(
                0, 0, width, height, fill=BLACK, outline="", tags="base")
            self.canvas.tag_lower(self.background_base_id)
        else:
            self.canvas.coords(self.background_base_id, 0, 0, width, height)

        # Keep the background at the bottom, then keep one persistent scanline
        # layer above it. The scanlines are never rebuilt while scrolling.
        self.draw_background()
        if not self.canvas.find_withtag("scanlines"):
            self.draw_scanlines()
        else:
            self.canvas.tag_raise("scanlines")
        self.draw_header()
        if self.page == "folders" and self.fp is not None:
            self.draw_folders_page()
            self.draw_footer()
            self.draw_notice()
            return
        self.draw_filters()
        self.draw_game_list()
        self.draw_scroll_arrows()
        self.draw_info()
        self.draw_right_artwork()
        self.draw_footer()
        self.draw_notice()

    # ------------------------------------------------------------
    # MOUSE
    # ------------------------------------------------------------

    def mouse_move(self, event):
        x, y = self.to_base(event.x, event.y)
        if self.page == "folders" and self.fp is not None:
            self._fp_mouse_move(x, y)
            return
        hit = None

        start = self.scroll_offset
        end = min(len(self.games), start + self.visible_rows)
        for index in range(start, end):
            visible_index = index - self.scroll_offset
            top = 140 + visible_index * 50
            left = 70 if index == self.selected else 30
            if left <= x <= 730 and top <= y <= top + 42:
                hit = index
                break

        if hit != self.hover_index:
            self.hover_index = hit
            self.draw()

    def mouse_click(self, event):
        x, y = self.to_base(event.x, event.y)
        if self.page == "folders" and self.fp is not None:
            self._fp_mouse_click(x, y)
            return

        # Filters consume their click and cannot fall through to game rows.
        filter_rects = [
            (30, 78, 120, 110),
            (126, 78, 226, 110),
            (232, 78, 332, 110),
            (338, 78, 438, 110),
        ]
        for index, (x1, y1, x2, y2) in enumerate(filter_rects):
            if x1 <= x <= x2 and y1 <= y <= y2:
                self.set_filter(index)
                return

        # Sort also consumes its click.
        if 470 <= x <= 730 and 78 <= y <= 110:
            self.cycle_sort()
            return

        x1, y1, x2, y2 = HIDE_BUTTON_RECT
        if x1 <= x <= x2 and y1 <= y <= y2:
            self.toggle_hide_uninstalled()
            return
        x1, y1, x2, y2 = FOLDERS_BUTTON_RECT
        if x1 <= x <= x2 and y1 <= y <= y2:
            self.open_game_folders()
            return

        start = self.scroll_offset
        end = min(len(self.games), start + self.visible_rows)
        for index in range(start, end):
            visible_index = index - self.scroll_offset
            top = 140 + visible_index * 50
            left = 70 if index == self.selected else 30

            if left <= x <= 730 and top <= y <= top + 42:
                if index == self.selected:
                    # Preserve the master behaviour: first click selects,
                    # second click on the selected row launches.
                    if self.mouse_selected_once:
                        self.launch_selected()
                        self.mouse_selected_once = False
                    else:
                        self.mouse_selected_once = True
                else:
                    self.selected = index
                    self.mouse_selected_once = True
                    self.load_selected_background()
                    self.request_draw()
                return

    # ------------------------------------------------------------
    # FULLSCREEN / RESIZE
    # ------------------------------------------------------------

    def close_input_devices(self):
        # Never call SDL/joystick quit from Tk's thread on Windows. The worker
        # owns those handles and shuts them down itself.
        if self._controller_worker_started:
            self._controller_worker_stop.set()
            thread = self._controller_worker_thread
            if thread is not None and thread.is_alive():
                thread.join(timeout=0.75)
            self._controller_worker_thread = None
            self._controller_worker_started = False

        self._windows_sdl_controller = None
        self._windows_sdl_controller_ready = False
        self._windows_pygame_joystick = None
        self._windows_pygame_ready = False

        for _path, fd in self._linux_input_devices:
            try:
                os.close(fd)
            except OSError:
                pass
        self._linux_input_devices.clear()
        for _path, fd in self._linux_js_devices:
            try:
                os.close(fd)
            except OSError:
                pass
        self._linux_js_devices.clear()
        self._linux_js_buttons.clear()
        self._linux_js_axes.clear()

    def toggle_fullscreen(self, _event=None):
        self.fullscreen = not self.fullscreen
        self.root.attributes("-fullscreen", self.fullscreen)
        self.root.update_idletasks()

    def exit_fullscreen(self, _event=None):
        if self.fullscreen:
            self.fullscreen = False
            self.root.attributes("-fullscreen", False)
            self.draw()

    def on_resize(self, _event=None):
        # Keep preloaded caches resident. If the user resizes to an unusual
        # size, the normal lazy cache path will add that one size; fullscreen
        # uses the screen dimensions already preloaded at launch.
        self.background_base_id = None
        self.canvas.delete("scanlines")
        self.background_pause_until = time.perf_counter() + 0.20
        self.draw()

    # ------------------------------------------------------------
    # BACKGROUND ANIMATION
    # ------------------------------------------------------------

    def animate_background(self):
        if time.perf_counter() < getattr(self, "background_pause_until", 0.0):
            self.root.after(BACKGROUND_UPDATE_MS, self.animate_background)
            return

        if self.background_processed is not None:
            render = BACKGROUND_RENDER_SCALE
            max_x = max(0, (self.background_processed.width - BASE_WIDTH * render) / render)
            max_y = max(0, (self.background_processed.height - BASE_HEIGHT * render) / render)

            now = time.perf_counter()
            if self.background_last_time is None:
                self.background_last_time = now
            dt = min(0.05, max(0.0, now - self.background_last_time))
            self.background_last_time = now

            self.background_x += self.background_dx * dt
            self.background_y += self.background_dy * dt

            if self.background_x <= 0:
                self.background_x = 0.0
                self.background_dx = abs(self.background_dx)
            elif self.background_x >= max_x:
                self.background_x = float(max_x)
                self.background_dx = -abs(self.background_dx)

            if self.background_y <= 0:
                self.background_y = 0.0
                self.background_dy = abs(self.background_dy)
            elif self.background_y >= max_y:
                self.background_y = float(max_y)
                self.background_dy = -abs(self.background_dy)

        self.update_background_frame()
        self.root.after(BACKGROUND_UPDATE_MS, self.animate_background)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    launcher = Launcher()
    launcher.root.protocol("WM_DELETE_WINDOW", lambda: (launcher.close_input_devices(), launcher.root.destroy()))
    launcher.run()
