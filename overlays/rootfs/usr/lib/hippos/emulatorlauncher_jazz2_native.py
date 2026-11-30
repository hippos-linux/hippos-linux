from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _load_hippos_conf,
    _run_game_command,
    _require_emulator_bin,
)

from HipposPaths import ROMS, SAVES
from emulatorlauncher_registry import Emulator, register

def launch_jazz2(ctx: LaunchContext) -> int:
    binary = _require_emulator_bin('jazz2-native')
    saves_dir = SAVES / 'jazz2'
    saves_dir.mkdir(parents=True, exist_ok=True)
    conf = _load_hippos_conf()
    env = _build_game_env(conf, ctx)
    env['XDG_DATA_HOME'] = str(ROMS)
    env['SDL_JOYSTICK_HIDAPI'] = '0'
    cmd = [str(binary), '/fullscreen', '/config', str(saves_dir / 'Jazz2.config')]
    return _run_game_command(ctx, cmd, env).returncode

register(Emulator('jazz2-native', launch_jazz2, binaries=('jazz2',)))
