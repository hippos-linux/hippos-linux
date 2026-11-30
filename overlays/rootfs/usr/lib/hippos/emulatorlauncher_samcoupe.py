from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _load_hippos_conf,
    _run_game_command,
    _require_emulator_bin_in_package,
)

from HipposPaths import SAVES
from emulatorlauncher_registry import Emulator, register

def launch_simcoupe(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin_in_package('samcoupe', 'samcoupe', 'simcoupe')
    (SAVES / ctx.system).mkdir(parents=True, exist_ok=True)
    conf = _load_hippos_conf()
    cmd = [str(bin_path), 'autoboot', '-disk1', str(ctx.rom)]
    env = _build_game_env(conf, ctx)
    result = _run_game_command(ctx, cmd, env)
    return result.returncode

register(Emulator('samcoupe', launch_simcoupe, binaries=('samcoupe', 'simcoupe')))
