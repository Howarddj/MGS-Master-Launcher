# -*- mode: python ; coding: utf-8 -*-
"""Release build for MGS Master Launcher.

Intentionally avoids collect_all() and UPX.  The application imports only
specific Pillow/pygame components, so PyInstaller's normal analysis plus the
pygame dynamic libraries is sufficient and keeps the bundle smaller/easier
to audit.
"""

from pathlib import Path
from PyInstaller.building.build_main import Analysis
from PyInstaller.building.api import PYZ, EXE, COLLECT
from PyInstaller.utils.hooks import collect_dynamic_libs, collect_data_files

ROOT = Path(SPEC).resolve().parent
SOURCE = str(ROOT / "MGS_Master_Launcher.py")

# ---- File properties (shown in Windows: right-click EXE > Properties > Details)
# EXEs with no version info look more suspicious to some antivirus heuristics.
# Change AUTHOR to your name or handle before building.
AUTHOR = "Unofficial fan project"
VERSION = "1.2.0.0"


def write_version_file(exe_name, description):
    """Write a PyInstaller version-resource file and return its path."""
    nums = tuple(int(x) for x in VERSION.split("."))
    fields = [
        ("CompanyName", AUTHOR),
        ("FileDescription", description),
        ("FileVersion", VERSION),
        ("InternalName", exe_name),
        ("LegalCopyright", "Unofficial fan tool. Not affiliated with or endorsed by Konami."),
        ("OriginalFilename", exe_name + ".exe"),
        ("ProductName", exe_name),
        ("ProductVersion", VERSION),
    ]
    strings = ",\n         ".join("StringStruct(%r, %r)" % f for f in fields)
    text = (
        "VSVersionInfo(\n"
        "  ffi=FixedFileInfo(filevers=%r, prodvers=%r, mask=0x3f, flags=0x0,\n"
        "                    OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),\n"
        "  kids=[\n"
        "    StringFileInfo([StringTable('040904B0', [%s])]),\n"
        "    VarFileInfo([VarStruct('Translation', [1033, 1200])])\n"
        "  ]\n"
        ")\n"
    ) % (nums, nums, strings)
    path = ROOT / ("version_info_%s.txt" % exe_name.replace(" ", "_"))
    path.write_text(text, encoding="utf-8")
    return str(path)


pygame_binaries = collect_dynamic_libs("pygame")
pygame_datas = collect_data_files(
    "pygame",
    excludes=[
        "examples/**",
        "tests/**",
        "**/examples/**",
        "**/tests/**",
    ],
)

# Only the launcher artwork is application data.  controller_mappings.json is
# bundled as a read-only starter database; the launcher writes user changes
# beside the EXE so they persist across one-file extraction runs.
backgrounds = []
background_dir = ROOT / "backgrounds"
if background_dir.is_dir():
    for path in background_dir.iterdir():
        if path.is_file():
            backgrounds.append((str(path), "backgrounds"))

mapping_file = ROOT / "controller_mappings.json"
if mapping_file.is_file():
    backgrounds.append((str(mapping_file), "."))

a = Analysis(
    [SOURCE],
    pathex=[str(ROOT)],
    binaries=pygame_binaries,
    datas=pygame_datas + backgrounds,
    hiddenimports=[
        "pygame.joystick",
        "pygame.event",
        "pygame._sdl2",
        "pygame._sdl2.controller",
        # Pillow's Tk bridge is loaded lazily, so PyInstaller misses it.
        "PIL._tkinter_finder",
        "PIL._imagingtk",
        "PIL.ImageTk",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "pygame.examples",
        "pygame.tests",
        "tkinter.test",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

# One-DIR build: a small EXE plus an "_internal" folder, instead of a single
# self-extracting EXE. One-file EXEs unpack themselves to a temp folder at
# launch, which antivirus heuristics tend to flag more often.
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MGS Master Launcher",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    version=write_version_file("MGS Master Launcher", "Unofficial launcher and controller helper for Steam games"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="MGS Master Launcher",
)
