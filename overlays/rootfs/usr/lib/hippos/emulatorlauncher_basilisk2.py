from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _require_emulator_bin,
    _load_hippos_conf,
    _log,
    _run_game_command,
)

from HipposPaths import BIOS, CONFIGS
from emulatorlauncher_registry import Emulator, register

_BASILISK2_ROM_DIR = BIOS / 'macintosh'

def launch_basilisk2(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('basilisk2')
    mac_rom = next((path for path in sorted(_BASILISK2_ROM_DIR.glob('*'))
                    if path.suffix.lower() == '.rom'), None)
    if mac_rom is None:
        _log.error("basilisk2: no Macintosh ROM (*.rom) in %s", _BASILISK2_ROM_DIR)
        return 1
    prefs = CONFIGS / 'basilisk2' / 'prefs'
    prefs.parent.mkdir(parents=True, exist_ok=True)
    managed = {
        'rom': str(mac_rom),
        'disk': str(ctx.rom),
        'nogui': 'true',
        'screen': 'dga/0/0',
    }
    kept = [line for line in (prefs.read_text(encoding='utf-8').splitlines() if prefs.exists() else [])
            if line.split(' ', 1)[0] not in managed]
    prefs.write_text('\n'.join([*kept, *(f'{key} {value}' for key, value in managed.items())]) + '\n',
                     encoding='utf-8')
    cmd = [str(bin_path), '--config', str(prefs)]
    env = _build_game_env(_load_hippos_conf(), ctx)
    return _run_game_command(ctx, cmd, env).returncode

register(Emulator('basilisk2', launch_basilisk2, binaries=('BasiliskII', 'basilisk2')))
