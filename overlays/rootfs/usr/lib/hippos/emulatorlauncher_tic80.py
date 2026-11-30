from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _require_emulator_bin,
    _load_hippos_conf,
    _run_game_command,
)

from HipposPaths import SAVES
from emulatorlauncher_registry import Emulator, register

def launch_tic80(ctx: LaunchContext) -> int:
    conf = _load_hippos_conf()
    saves_dir = SAVES / ctx.system
    saves_dir.mkdir(parents=True, exist_ok=True)

    bin_path = _require_emulator_bin('tic80')

    cmd = [str(bin_path), str(ctx.rom)]
    env = _build_game_env(conf, ctx)
    return _run_game_command(ctx, cmd, env).returncode

register(Emulator('tic80', launch_tic80, binaries=('tic80',)))
