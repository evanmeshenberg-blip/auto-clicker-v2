# -*- mode: python ; coding: utf-8 -*-
# PyInstaller build spec for Auto Clicker Pro.
# Build locally (on Windows) with:   pyinstaller AutoClicker.spec
# The GitHub Actions workflow runs this automatically on a Windows runner.

import os

block_cipher = None

# Only pass an icon if one is actually present, so the build never fails
# just because icon.ico hasn't been added yet.
_icon = 'icon.ico' if os.path.exists('icon.ico') else None

# Bundle the icon alongside the exe (the app loads it at runtime if present).
_datas = [('icon.ico', '.')] if os.path.exists('icon.ico') else []

a = Analysis(
    ['auto_clicker.py'],
    pathex=[],
    binaries=[],
    datas=_datas,
    hiddenimports=['pynput.keyboard._win32', 'pynput.mouse._win32'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='AutoClickerPro',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,          # windowed app, no console
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=_icon,
)
