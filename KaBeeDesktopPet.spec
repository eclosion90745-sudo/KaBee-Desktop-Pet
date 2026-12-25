# PyInstaller one-file Windows build spec for KaBee Desktop Pet.
from pathlib import Path

ROOT = Path(SPECPATH)
RESOURCE_NAMES = [
    'pet_walk.gif',
    'pet_eat_cookie.gif',
    'pet_drink_milk.gif',
    'pet_eat_strawberry.gif',
    'KaBee_待機_01_小蝴蝶飛過_眼睛追視_透明(1).gif',
    'KaBee_BEE69F_02_B7E5B3BCE69B9CE7BC_80E68E.gif',
    'KaBee_低落限定待機.gif',
    'KaBee_hungry.gif',
    'KaBee_睡覺_01_打瞌睡點頭_透明(1).gif',
    '熟睡動畫(2).gif',
    'KaBee_睡覺_03_做美夢星星漂浮_透明(1).gif',
    'KaBee_icon.png',
    'KaBee.ico',
    'version.txt',
    'update_config.json',
    'apply_windows_update.ps1',
]
DATA_FILES = [(str(ROOT / name), '.') for name in RESOURCE_NAMES]

a = Analysis(
    [str(ROOT / 'desktop_pet.py')],
    pathex=[str(ROOT)],
    binaries=[],
    datas=DATA_FILES,
    hiddenimports=['PIL.ImageTk', 'PIL.GifImagePlugin', 'PIL.ImageOps'],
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
    name='KaBeeDesktopPet',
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
    icon=str(ROOT / 'KaBee.ico'),
)
