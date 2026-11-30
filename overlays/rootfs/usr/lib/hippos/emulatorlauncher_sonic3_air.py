from __future__ import annotations

import json

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _load_hippos_conf,
    _run_game_command,
    _require_emulator_bin,
)

from HipposPaths import CONFIGS
from emulatorlauncher_registry import Emulator, register

SONIC3AIR_ROM = 'Sonic_Knuckles_wSonic3.bin'

def launch_sonic3air(ctx: LaunchContext) -> int:
    binary = _require_emulator_bin('sonic3-air')
    settings_file = CONFIGS / 'Sonic3AIR' / 'settings.json'
    settings_file.parent.mkdir(parents=True, exist_ok=True)
    settings = json.loads(settings_file.read_text(encoding='utf-8')) if settings_file.exists() else {}
    game_dir = ctx.rom if ctx.rom.is_dir() else ctx.rom.parent
    settings['Fullscreen'] = 1
    settings['RomPath'] = str(game_dir / SONIC3AIR_ROM)
    settings_file.write_text(json.dumps(settings, indent=2), encoding='utf-8')

    conf = _load_hippos_conf()
    env = _build_game_env(conf, ctx)
    env['XDG_DATA_HOME'] = str(CONFIGS)
    env['SDL_JOYSTICK_HIDAPI'] = '0'
    return _run_game_command(ctx, [str(binary)], env, cwd=binary.parent).returncode

register(Emulator('sonic3-air', launch_sonic3air, binaries=('sonic3air_linux',)))
