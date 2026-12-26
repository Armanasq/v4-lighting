# The Windows program, built by build.py: one folder with two programs that share it. V4Lighting.exe has no console window and is what the
# Start menu and sign-in open; v4lighting-cli.exe is the same app with input and output, for commands and for the app's own processes.
import os
import re
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).resolve().parents[1]
WORK = Path(os.environ["V4_BUILD"])  # where build.py put the icon and the version resource


def tree():
    """The app's files at the places they have in the repository: modules read their neighbors (engine sources, pages, product lists)."""
    for path in sorted((ROOT / "v4").rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".so":
            yield str(path), str(path.parent.relative_to(ROOT))


analysis = Analysis([str(ROOT / "v4lighting.py")], pathex=[str(ROOT)], datas=[*tree(), (str(ROOT / "LICENSE"), ".")],
                    hiddenimports=["hid", *collect_submodules("v4"), *collect_submodules("winrt")],
                    excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineQuick", "PySide6.QtWebEngineWidgets", "ziglang"])
# Parts of Qt that PyInstaller takes along and nothing here imports: the pages use QtQuick with the Basic controls, Effects, Shapes, Dialogs
# and Quick3D, on Direct3D, in English. The self-test compiles every page, so a part that is missing after all fails the build.
UNUSED = re.compile(r"""^PySide6[\\/](?:
    opengl32sw\.dll | translations[\\/] | qml[\\/]Qt5Compat[\\/] | qml[\\/]QtQuick[\\/]VirtualKeyboard[\\/]
  | qml[\\/]QtQuick[\\/]Controls[\\/](?:FluentWinUI3|Imagine|Material|Universal)[\\/]
  | Qt6(?:QuickControls2(?:FluentWinUI3|Imagine|Material|Universal)\w*|VirtualKeyboard\w*|Graphs\w*|3D\w+|LabsStyleKit|Quick3DPhysics\w*
        |Quick3DParticles\w*|Charts\w*|DataVisualization\w*|WebEngine\w*|Pdf\w*)\.dll
  | qml[\\/](?:QtGraphs|QtCharts|QtDataVisualization|Qt3D|QtWebEngine|QtWebView)[\\/]
  | qml[\\/]QtQuick3D[\\/](?:Particles3D|Physics)[\\/]
)""", re.VERBOSE)
analysis.binaries = [entry for entry in analysis.binaries if not UNUSED.match(entry[0])]
analysis.datas = [entry for entry in analysis.datas if not UNUSED.match(entry[0])]
archive = PYZ(analysis.pure)
options = dict(exclude_binaries=True, icon=str(WORK / "icon.ico"), version=str(WORK / "version.txt"), upx=False)
window = EXE(archive, analysis.scripts, name="V4Lighting", console=False, **options)
console = EXE(archive, analysis.scripts, name="v4lighting-cli", console=True, **options)
COLLECT(window, console, analysis.binaries, analysis.datas, name="V4 Lighting", upx=False)
