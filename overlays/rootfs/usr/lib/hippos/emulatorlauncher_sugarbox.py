from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _require_emulator_bin,
    _load_hippos_conf,
    _log,
    _run_game_command,
    generate_sdl_game_controller_config,
)

from HipposPaths import CONFIGS, SAVES
from emulatorlauncher_registry import Emulator, register

def launch_sugarbox(ctx: LaunchContext) -> int:
    conf = _load_hippos_conf()
    saves_dir = SAVES / ctx.system
    cfg_dir   = CONFIGS / 'sugarbox'
    saves_dir.mkdir(parents=True, exist_ok=True)
    cfg_dir.mkdir(parents=True, exist_ok=True)

    bin_path = _require_emulator_bin('SugarboxV2', 'sugarbox')

    if ctx.rom.suffix.lower() != '.cpr':
        _log.error("sugarbox: only .cpr cartridges can be started directly: %s", ctx.rom)
        return 1
    cmd = [str(bin_path), '--cart', str(ctx.rom)]
    env = _build_game_env(conf, ctx)
    env['XDG_CONFIG_HOME'] = str(cfg_dir)
    env['SDL_GAMECONTROLLERCONFIG'] = generate_sdl_game_controller_config(ctx.controllers)
    return _run_game_command(ctx, cmd, env).returncode

register(Emulator('sugarbox', launch_sugarbox, binaries=('sugarbox', 'SugarboxV2')))
