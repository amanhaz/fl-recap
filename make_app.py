"""Builds the downloadable app: python make_app.py  (needs: pip install pyinstaller pillow)"""
import os, sys
from pathlib import Path
import PyInstaller.__main__
from PIL import Image, ImageDraw

VERSION = os.environ.get("VERSION", "1.0.0").lstrip("v")
build = Path("build"); build.mkdir(exist_ok=True)

# Icon: a few steps of the sequencer
im = Image.new("RGB", (1024, 1024), "#ffd02e"); d = ImageDraw.Draw(im)
for y, row in enumerate(("1010", "0110", "1101", "1011")):
    for x, on in enumerate(row): d.rectangle([112 + x * 208, 112 + y * 208, 112 + x * 208 + 175, 112 + y * 208 + 175], fill="#000" if on == "1" else "#e0b628")
icon = build / ("icon.ico" if sys.platform == "win32" else "icon.icns")
im.save(icon, **({"sizes": [(n, n) for n in (16, 24, 32, 48, 64, 128, 256)]} if sys.platform == "win32" else {}))

args = ["recap.py", "--name", "FL Recap" if sys.platform == "darwin" else "FL-Recap", "--windowed", "--noconfirm", "--clean", "--icon", str(icon)]
args += ["--hidden-import", "tkinter", "--hidden-import", "tkinter.filedialog"]
for f in ("template.html", "setup.html"): args += ["--add-data", f"{f}{os.pathsep}."]
if sys.platform == "win32":
    n = tuple((list(map(int, VERSION.split("."))) + [0] * 4)[:4])
    info = {"FileDescription": "FL Recap", "ProductName": "FL Recap", "CompanyName": "Aman Hazarika", "LegalCopyright": "MIT License", "FileVersion": VERSION, "ProductVersion": VERSION, "OriginalFilename": "FL-Recap.exe"}
    (build / "version.txt").write_text(f"VSVersionInfo(ffi=FixedFileInfo(filevers={n}, prodvers={n}), kids=[StringFileInfo([StringTable('040904B0', [{', '.join(f'StringStruct({k!r}, {v!r})' for k, v in info.items())}])]), VarFileInfo([VarStruct('Translation', [1033, 1200])])])")
    args += ["--onefile", "--version-file", str(build / "version.txt")]
PyInstaller.__main__.run(args)
