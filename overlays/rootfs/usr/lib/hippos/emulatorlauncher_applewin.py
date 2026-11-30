from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _require_emulator_bin,
    _load_hippos_conf,
    _run_game_command,
)

from HipposPaths import CONFIGS, SAVES
from emulatorlauncher_registry import Emulator, register

def launch_applewin(ctx: LaunchContext) -> int:
    conf = _load_hippos_conf()
    saves_dir = SAVES / ctx.system
    cfg_dir   = CONFIGS / 'applewin'
    saves_dir.mkdir(parents=True, exist_ok=True)
    cfg_dir.mkdir(parents=True, exist_ok=True)

    bin_path = _require_emulator_bin('applewin')

    ext = ctx.rom.suffix.lower()
    cmd = [str(bin_path)]
    if ext in ('.dsk', '.do', '.po', '.nib', '.woz', '.2mg'):
        cmd += ['-1', str(ctx.rom)]
    else:
        cmd.append(str(ctx.rom))

    env = _build_game_env(conf, ctx)
    env['XDG_CONFIG_HOME'] = str(cfg_dir)
    return _run_game_command(ctx, cmd, env).returncode

register(Emulator('applewin', launch_applewin, binaries=('sa2', 'qapple', 'applen', 'applewin', 'AppleWin')))
