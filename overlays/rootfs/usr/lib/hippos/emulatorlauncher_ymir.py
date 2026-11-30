from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _require_emulator_bin,
    _load_hippos_conf,
    _run_game_command,
    generate_sdl_game_controller_config,
)

from HipposPaths import BIOS, CONFIGS, SAVES, SCREENSHOTS
from emulatorlauncher_registry import Emulator, register

def launch_ymir(ctx: LaunchContext) -> int:
    conf = _load_hippos_conf()
    saves_dir = SAVES / ctx.system
    cfg_dir   = CONFIGS / 'ymir'
    saves_dir.mkdir(parents=True, exist_ok=True)
    cfg_dir.mkdir(parents=True, exist_ok=True)

    bin_path = _require_emulator_bin('ymir')

    cfg_file = cfg_dir / 'Ymir.toml'
    if not cfg_file.exists():
        cfg_file.write_text(
            f"[General.PathOverrides]\n"
            f"BackupMemory = '{saves_dir}'\n"
            f"IPLROMImages = '{BIOS}'\n"
            f"Screenshots = '{SCREENSHOTS}'\n"
        )

    cmd = [str(bin_path), '--profile', str(cfg_dir), '--fullscreen', str(ctx.rom)]
    env = _build_game_env(conf, ctx)
    env['SDL_GAMECONTROLLERCONFIG'] = generate_sdl_game_controller_config(ctx.controllers)
    return _run_game_command(ctx, cmd, env).returncode

register(Emulator('ymir', launch_ymir))
