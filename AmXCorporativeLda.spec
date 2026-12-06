# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['Versionv3.py'],
    pathex=[],
    binaries=[],
    datas=[('amx_logo.png', '.'), ('amx.ico', '.')],
    hiddenimports=['airgames', 'airemulation', 'airsettings', 'airservers', 'airproviders', 'tools_hash_ident', 'tools_jwt_inspector', 'tools_subnet_calc', 'console_pro', 'amx_browser_pro', 'amx_online_tracker', 'amx_sentinela', 'amx_free_auth'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='AmXCorporativeLda',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='amx.ico',
)
