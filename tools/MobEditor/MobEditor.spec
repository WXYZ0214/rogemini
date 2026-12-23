# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['C:\\Users\\adi\\Desktop\\Pandas-1.2.4\\tools\\MobEditor\\_entry.py'],
    pathex=['C:\\Users\\adi\\Desktop\\Pandas-1.2.4\\tools\\MobEditor'],
    binaries=[],
    datas=[],
    hiddenimports=['yaml', 'mob_editor', 'mob_editor.app', 'mob_editor.mob_db', 'mob_editor.spawn_db', 'mob_editor.fields', 'mob_editor.paths', 'mob_editor.report', 'mob_editor.item_db', 'mob_editor.item_edit', 'mob_editor.item_tab', 'mob_editor.drops_conf'],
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
    [],
    exclude_binaries=True,
    name='MobEditor',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='MobEditor',
)
