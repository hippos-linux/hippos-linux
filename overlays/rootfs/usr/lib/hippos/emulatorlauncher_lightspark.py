from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _load_hippos_conf,
    _run_game_command,
    _require_emulator_bin,
)

from emulatorlauncher_registry import Emulator, register

def launch_lightspark(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('lightspark')
    conf = _load_hippos_conf()
    cmd = [str(bin_path), '-fs', '-s', 'local-with-networking', str(ctx.rom)]
    env = _build_game_env(conf, ctx)
    result = _run_game_command(ctx, cmd, env)
    return result.returncode

register(Emulator('lightspark', launch_lightspark, binaries=('lightspark',)))
