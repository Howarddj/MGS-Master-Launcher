# -*- mode: python ; coding: utf-8 -*-
"""Release build for MGS Controller Mapper.

The mapper is a windowed (visual) app that only needs pygame's joystick,
event, display, draw and font functionality.  Do not collect the complete
pygame distribution and do not use UPX compression.
"""

from pathlib import Path
from PyInstaller.building.build_main import Analysis
from PyInstaller.building.api import PYZ, EXE, COLLECT
from PyInstaller.utils.hooks import collect_dynamic_libs, collect_data_files

ROOT = Path(SPEC).resolve().parent
SOURCE = str(ROOT / "MGS_Controller_Mapper.py")

# ---- File properties (shown in Windows: right-click EXE > Properties > Details)
# EXEs with no version info look more suspicious to some antivirus heuristics.
# Change AUTHOR to your name or handle before building.
AUTHOR = "Unofficial fan project"
VERSION = "1.0.0.0"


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

a = Analysis(
    [SOURCE],
    pathex=[str(ROOT)],
    binaries=pygame_binaries,
    datas=pygame_datas,
    hiddenimports=[
        "pygame.joystick",
        "pygame.event",
        "pygame.display",
        "pygame.draw",
        "pygame.font",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "pygame.examples",
        "pygame.tests",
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
    name="MGS Controller Mapper",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    version=write_version_file("MGS Controller Mapper", "Unofficial controller input mapping tool"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="MGS Controller Mapper",
)
