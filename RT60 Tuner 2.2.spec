# -*- mode: python ; coding: utf-8 -*-


import sys
from pathlib import Path
from importlib.metadata import distribution

notices = [
    ('LICENSE', 'licenses/rt60-tuner'),
    ('third_party/cython-hidapi/LICENSE-bsd.txt', 'licenses/cython-hidapi'),
    ('third_party/hidapi/LICENSE-bsd.txt', 'licenses/hidapi'),
    ('third_party/openssl/*.txt', 'licenses/openssl'),
    ('third_party/zlib/LICENSE.txt', 'licenses/zlib'),
    ('third_party/tcl/license.terms', 'licenses/tcl'),
    (str(Path(sys.base_prefix) / 'LICENSE.txt'), 'licenses/python'),
]
bootloader = distribution('pyinstaller')
copying = next(f for f in bootloader.files if f.name == 'COPYING.txt')
notices.append((str(bootloader.locate_file(copying)), 'licenses/pyinstaller'))

a = Analysis(
    ['tuner.py'],
    pathex=[],
    binaries=[],
    datas=notices,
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
    name='RT60 Tuner 2.2',
    version='windows/version_info.txt',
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
)
