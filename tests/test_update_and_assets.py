from __future__ import annotations
import ast
from base64 import b64decode
import hashlib
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import desktop_pet as appmod

# --- Version and update-manifest unit tests ---
assert appmod.version_key('v1.1.0') == appmod.version_key('1.1.0.0')
assert appmod.is_newer_version('1.1.0', '1.1.1')
assert not appmod.is_newer_version('1.1.0', '1.1.0')
assert not appmod.is_newer_version('1.1.0', '1.0.9')
valid_manifest = {
    'version': '1.1.1',
    'download_url': 'https://example.com/KaBeeDesktopPet.exe',
    'sha256': 'a' * 64,
    'release_notes': 'test'
}
assert appmod.validate_update_manifest(valid_manifest)['version'] == '1.1.1'
for bad in [
    {**valid_manifest, 'download_url': 'http://example.com/KaBeeDesktopPet.exe'},
    {**valid_manifest, 'download_url': 'https://example.com/update.zip'},
    {**valid_manifest, 'sha256': 'bad'},
    {**valid_manifest, 'version': 'version 1.1.1'},
]:
    try:
        appmod.validate_update_manifest(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f'Invalid update manifest was accepted: {bad}')

# Test verified downloader without network by mocking HTTPS response bytes.
payload = b'fake-windows-exe-binary'
expected = hashlib.sha256(payload).hexdigest()
class FakeResponse:
    def __init__(self, data): self._data = data; self._sent = False
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def geturl(self): return 'https://example.com/KaBeeDesktopPet.exe'
    def read(self, size=-1):
        if self._sent: return b''
        self._sent = True
        return self._data
with tempfile.TemporaryDirectory() as temp:
    dest = Path(temp) / 'update.exe'
    with patch.object(appmod, 'open_update_url', return_value=FakeResponse(payload)):
        appmod.download_verified_update('https://example.com/KaBeeDesktopPet.exe', expected, dest)
    assert dest.read_bytes() == payload
    with patch.object(appmod, 'open_update_url', return_value=FakeResponse(payload)):
        try:
            appmod.download_verified_update('https://example.com/KaBeeDesktopPet.exe', '0' * 64, dest)
        except ValueError:
            pass
        else:
            raise AssertionError('Bad SHA-256 was accepted')
    assert dest.read_bytes() == payload
    assert not dest.with_suffix('.exe.part').exists()

# Exercise the manifest fetch parser through a mocked HTTPS response.
manifest_bytes = json.dumps(valid_manifest).encode('utf-8')
class JsonResponse:
    def __init__(self, data): self._data = data
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def geturl(self): return 'https://example.com/update.json'
    def read(self, size=-1): return self._data
with patch.object(appmod, 'open_update_url', return_value=JsonResponse(manifest_bytes)) as mocked_request:
    assert appmod.load_update_manifest('https://example.com/update.json')['version'] == '1.1.1'
    assert mocked_request.call_args.args[0].get_header('User-agent').encode('ascii') == b'KaBeeDesktopPet'

# Verify PowerShell receives paths as data and the helper is bundled intact.
with tempfile.TemporaryDirectory() as temp:
    fake_staged = Path(temp) / 'KaBee_%_測試.exe'
    updater_probe = appmod.DesktopPet.__new__(appmod.DesktopPet)
    with patch.object(appmod, 'DATA_DIR', Path(temp)), patch.object(appmod.subprocess, 'Popen') as mocked_popen:
        updater_probe._schedule_windows_update(fake_staged, expected)
    commands = mocked_popen.call_args.args[0]
    assert commands[-2] == '-EncodedCommand'
    assert b64decode(commands[-1]).decode('utf-16le') == appmod.WINDOWS_UPDATE_SCRIPT.read_text(encoding='utf-8-sig')
    environment = mocked_popen.call_args.kwargs['env']
    assert environment['KABEE_UPDATE_STAGED'] == str(fake_staged.resolve())
    assert environment['KABEE_UPDATE_SHA256'] == expected

# --- Asset tests ---
assert appmod.WALK_GIF_PATH.is_file()
for key in ('cookie', 'milk', 'strawberry'):
    frames, durations = appmod.DesktopPet.__new__(appmod.DesktopPet).load_food_gif(key)
    assert frames and len(frames) == len(durations)

walk_frames, walk_durations = appmod.load_gif_frames(appmod.WALK_GIF_PATH, 'walk')
assert walk_frames and len(walk_frames) == len(walk_durations)
assert appmod.ICON_PATH.is_file() and appmod.ICON_PNG_PATH.is_file()
assets = ast.parse((ROOT / 'KaBeeDesktopPet.spec').read_text(encoding='utf-8'))
bundled_names = next(ast.literal_eval(node.value) for node in assets.body
                     if isinstance(node, ast.Assign) and node.targets[0].id == 'RESOURCE_NAMES')
assert all((ROOT / name).is_file() for name in bundled_names)
for path in [*appmod.SLEEP_GIF_PATHS.values(), appmod.STANDBY_BUTTERFLY_GIF_PATH,
             appmod.STANDBY_IDLE_GIF_PATH, appmod.SAD_STANDBY_GIF_PATH, appmod.HUNGRY_STANDBY_GIF_PATH]:
    assert path.name in bundled_names
    assert appmod.load_gif_frames(path)[0]
assert appmod.WINDOWS_UPDATE_SCRIPT.name in bundled_names

print('Unit tests PASSED: version, HTTPS manifest and download, SHA-256, update helper, and bundled assets.')
