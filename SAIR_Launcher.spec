# -*- mode: python ; coding: utf-8 -*-

import sys
import os

block_cipher = None

a = Analysis(
    ['bundled_launcher.py'],
    pathex=['.', 'sair-dashboard'],
    binaries=[],
    datas=[
        ('sair-dashboard/dist', 'sair-dashboard/dist'),
        ('config', 'config'),
        ('models', 'models'),
        ('mediamtx', '.'),
        ('sair-dashboard/mediamtx.yml', '.'),
        ('sair-dashboard/server.py', 'sair-dashboard'),
        ('core', 'core'),
        ('detection', 'detection'),
        ('engine', 'engine'),
        # Include requirements for reference, though not used by runtime
        ('requirements.txt', '.'),
    ],
    hiddenimports=[
        'uvicorn.logging',
        'uvicorn.loops',
        'uvicorn.loops.auto',
        'uvicorn.protocols',
        'uvicorn.protocols.http',
        'uvicorn.protocols.http.auto',
        'uvicorn.lifespan',
        'uvicorn.lifespan.on',
        'engine',
        'detection',
        'core',
        'sqlite3',
        'PIL',
        'cv2',
        'ultralytics',
        'numpy',
        'yaml',
        'pydantic',
        'fastapi',
        'watchfiles',
        'websockets'
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'matplotlib', 'notebook', 'ipython'],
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
    name='SAIR_Launcher',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
