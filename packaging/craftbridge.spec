# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 单文件打包配置。

用法（在项目根目录）：
    python -m PyInstaller --noconfirm --distpath dist/qt --workpath build/qt packaging/craftbridge.spec
产物：dist/qt/OnionMinecraftLauncher.exe

说明：
- Qt 前端使用项目私有 .deps/qt 中的 PySide6 Essentials；旧 Tk 前端不包含在新产物中。
- Python 游戏管理、下载、账号和恢复模块沿用；Pillow 仅用于开发验收，不随 Qt 产品打包。
- 不打包游戏、运行配置或账号：统一数据保存到 exe 旁隐藏的 onionmcl.json，
  游戏默认使用 F:\\.minecraft，runtime 保存在 exe 旁，
  Java 与游戏文件按需下载，保持安装包体积最小。
"""

from pathlib import Path
import os,runpy,json

ROOT = Path(SPECPATH).resolve().parent  # SPECPATH 是 spec 所在目录（packaging/）
QT = Path(os.environ.get('ONION_QT_PATH', str(ROOT/'.deps/qt')))
profile_path=ROOT/'packaging/build-profile.json'
profile=json.loads(profile_path.read_text(encoding='utf-8')) if profile_path.exists() else {}
thunion=profile.get('edition')=='thunion'
web_binaries=[(str(QT/'PySide6/Qt6WebView.dll'),'PySide6'),
              (str(QT/'PySide6/plugins/webview/qtwebview_webview2.dll'),'PySide6/plugins/webview')] if thunion else []

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT), str(QT)],
    binaries=[(str(ROOT / 'assets/native/onion_seedmap.dll'), 'assets/native')]+web_binaries,
    datas=[(str(ROOT / "assets" / "craftbridge.ico"), "assets"),
           (str(ROOT / "assets" / "microsoft-app.json"), "assets"),
           (str(ROOT / "launcher/native/cubiomes/LICENSE"), "assets/licenses/cubiomes")],
    hiddenimports=["PySide6.QtWidgets"]+(["PySide6.QtWebView"] if thunion else []),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[str(ROOT / 'packaging/qt_unpack.py')],
    excludes=["tests", "scripts", "pytest", "numpy", "matplotlib", "pandas", "tkinter", "launcher.ui", "PIL", "unittest"]+([] if thunion else ['launcher.club_services','launcher.qtui.club_services','launcher.qtui.web_tools']),
    noarchive=False,
    optimize=0,
)
# The launcher paints QWidgets/QImages with QPainter and has no OpenGL/Quick
# surface. The 20 MB llvmpipe DLL is an OpenGL implementation, not a QWidget
# raster renderer. Keep all language files and Qt plugins (including alternate
# platforms and image codecs); only omit this unused software OpenGL library.
a.binaries=[entry for entry in a.binaries if Path(entry[0]).name.lower()!='opengl32sw.dll']
if os.environ.get('ONION_PACK_QT','1')!='0':
    runpy.run_path(str(ROOT/'packaging/qt_payload.py'))['compress_payload'](a,ROOT)
from PyInstaller.archive.writers import ZlibArchiveWriter
ZlibArchiveWriter._COMPRESSION_LEVEL = 9
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="OnionMinecraftLauncher",
    version=str(ROOT / "packaging" / "windows-version.txt"),
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / "assets" / "craftbridge.ico"),
)
