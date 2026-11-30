from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _load_hippos_conf,
    _run_game_command,
    _require_emulator_bin,
)

from emulatorlauncher_registry import Emulator, register

def launch_openjazz(ctx: LaunchContext) -> int:
    binary = _require_emulator_bin('openjazz')
    game_dir = ctx.rom if ctx.rom.is_dir() else ctx.rom.parent
    conf = _load_hippos_conf()
    env = _build_game_env(conf, ctx)
    return _run_game_command(ctx, [str(binary), '-f', f'{game_dir}/'], env).returncode

register(Emulator('openjazz', launch_openjazz, binaries=('OpenJazz',)))
