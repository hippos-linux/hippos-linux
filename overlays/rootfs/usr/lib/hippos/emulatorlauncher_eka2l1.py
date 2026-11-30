from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _require_emulator_bin,
    _run_game_command,
    _load_effective_hippos_conf,
)

from HipposPaths import CONFIGS
from emulatorlauncher_registry import Emulator, register

def launch_eka2l1(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('eka2l1')

    cmd = [str(bin_path), '--fullscreen']
    if ctx.rom.suffix.lower() in ('.sis', '.sisx'):
        cmd += ['--install', str(ctx.rom)]
    else:
        cmd += ['--mount', str(ctx.rom), '--runng']

    conf = _load_effective_hippos_conf()
    env = _build_game_env(conf, ctx)
    env['XDG_DATA_HOME'] = str(CONFIGS)
    return _run_game_command(ctx, cmd, env).returncode

register(Emulator('eka2l1', launch_eka2l1, binaries=('eka2l1_qt', 'eka2l1')))
