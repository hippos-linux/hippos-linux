from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _load_hippos_conf,
    _run_game_command,
    generate_sdl_game_controller_config,
    _require_emulator_bin,
)

from HipposPaths import SAVES, USERDATA
from emulatorlauncher_registry import Emulator, register

def launch_uqm(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('urquan', 'uqm')
    saves_dir = SAVES / 'uqm'
    roms_dir = USERDATA / 'roms' / 'uqm'
    for d in (saves_dir / 'teams', saves_dir / 'save'):
        d.mkdir(parents=True, exist_ok=True)
    (roms_dir / 'version').touch(exist_ok=True)
    conf = _load_hippos_conf()
    cmd = [str(bin_path), f'--contentdir={roms_dir}', f'--configdir={saves_dir}']
    env = _build_game_env(conf, ctx)
    env['SDL_GAMECONTROLLERCONFIG'] = generate_sdl_game_controller_config(ctx.controllers)
    result = _run_game_command(ctx, cmd, env)
    return result.returncode

register(Emulator('uqm', launch_uqm))
