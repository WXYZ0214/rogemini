# -*- mode: python ; coding: utf-8 -*-
# 打包：自由仙境更新登入器_v3.exe（源碼 updater_v3.py）
# 不用 UPX（降低防毒誤報）；單檔模式（自我更新只需換一個檔）；附 Windows 版本資訊。
# 測試用：環境變數 FREERO_V3_SRC 可指定另一份源碼（例如改版號做 3.0.1 自我更新測試）。
import os
import re

src = os.environ.get('FREERO_V3_SRC') or os.path.join(SPECPATH, 'updater_v3.py')
with open(src, encoding='utf-8') as f:
    ver = re.search(r'^APP_VERSION\s*=\s*"([0-9.]+)"', f.read(), re.M).group(1)
nums = [int(x) for x in ver.split('.')] + [0, 0, 0, 0]
nums = nums[:4]
vt = '(%d, %d, %d, %d)' % tuple(nums)
vs = '.'.join(str(n) for n in nums)

version_file = os.path.join(workpath, 'version_info_v3.txt')
os.makedirs(workpath, exist_ok=True)
with open(version_file, 'w', encoding='utf-8') as f:
    f.write(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={vt}, prodvers={vt}, mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([
      StringTable('040404B0', [
        StringStruct('CompanyName', '自由仙境'),
        StringStruct('FileDescription', '自由仙境更新登入器'),
        StringStruct('FileVersion', '{vs}'),
        StringStruct('InternalName', 'FreeROLauncherV3'),
        StringStruct('LegalCopyright', 'Copyright (C) 自由仙境'),
        StringStruct('OriginalFilename', '自由仙境更新登入器_v3.exe'),
        StringStruct('ProductName', '自由仙境更新登入器'),
        StringStruct('ProductVersion', '{vs}')])
    ]),
    VarFileInfo([VarStruct('Translation', [0x0404, 1200])])
  ]
)
""")

a = Analysis(
    [src],
    pathex=[],
    binaries=[],
    datas=[(os.path.join(SPECPATH, 'updater.ico'), '.')],
    hiddenimports=[],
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
    name='自由仙境更新登入器_v3',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[os.path.join(SPECPATH, 'updater.ico')],
    version=version_file,
)
