from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _conf_value,
    _require_emulator_bin,
    _load_hippos_conf,
    _run_game_command,
)

from HipposPaths import CONFIGS, SAVES
from emulatorlauncher_registry import Emulator, register

def launch_easyrpg(ctx: LaunchContext) -> int:
    conf = _load_hippos_conf()
    rom = ctx.rom
    save_dir = SAVES / 'easyrpg' / rom.name
    cfg_dir  = CONFIGS / 'easyrpg'
    save_dir.mkdir(parents=True, exist_ok=True)
    cfg_dir.mkdir(parents=True, exist_ok=True)

    bin_path = _require_emulator_bin('easyrpg-player', 'easyrpg')

    encoding = _conf_value(conf, f'{ctx.system}.encoding', 'auto')
    cmd = [
        str(bin_path),
        '--encoding',     encoding,
        '--save-path',    str(save_dir),
        '--project-path', str(rom),
        '--fullscreen',
    ]
    env = _build_game_env(conf, ctx)
    return _run_game_command(ctx, cmd, env).returncode

register(Emulator('easyrpg', launch_easyrpg, binaries=('easyrpg-player', 'easyrpg')))
