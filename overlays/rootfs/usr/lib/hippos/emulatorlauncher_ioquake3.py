from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _load_hippos_conf,
    _run_game_command,
    generate_sdl_game_controller_config,
    _require_emulator_bin,
)

from emulatorlauncher_registry import Emulator, register

def launch_ioquake3(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('ioquake3')
    conf = _load_hippos_conf()
    cmd: list[str] = [str(bin_path)]
    try:
        args = ctx.rom.read_text(encoding='utf-8').strip().split()
        cmd.extend(args)
    except OSError:
        pass
    env = _build_game_env(conf, ctx)
    env['SDL_GAMECONTROLLERCONFIG'] = generate_sdl_game_controller_config(ctx.controllers)
    result = _run_game_command(ctx, cmd, env, cwd=ctx.rom.parent)
    return result.returncode

register(Emulator('ioquake3', launch_ioquake3))
