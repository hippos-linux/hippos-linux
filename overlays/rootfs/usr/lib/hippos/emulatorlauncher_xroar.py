from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _conf_value,
    _require_emulator_bin,
    _load_hippos_conf,
    _run_game_command,
    generate_sdl_game_controller_config,
)

from HipposPaths import BIOS, CONFIGS, SAVES
from emulatorlauncher_registry import Emulator, register

_XROAR_MACHINES = {
    'coco':     'coco2bus',
    'dragon64': 'dragon64',
    'mc10':     'mc10',
}

def launch_xroar(ctx: LaunchContext) -> int:
    conf = _load_hippos_conf()
    saves_dir = SAVES / ctx.system
    cfg_dir   = CONFIGS / 'xroar'
    saves_dir.mkdir(parents=True, exist_ok=True)
    cfg_dir.mkdir(parents=True, exist_ok=True)

    bin_path = _require_emulator_bin('xroar')

    machine = _conf_value(conf, 'xroar.machine',
                          _XROAR_MACHINES.get(ctx.system, 'coco2bus'))

    conf_file = cfg_dir / 'xroar.conf'
    with conf_file.open('w') as f:
        f.write(f'rompath {BIOS}/xroar\n')
        f.write(f'default-machine {machine}\n')
        f.write('ao-volume 100\n')
        f.write('fs\n')

    cmd = [str(bin_path), '-C', str(conf_file), str(ctx.rom)]
    env = _build_game_env(conf, ctx)
    env['SDL_GAMECONTROLLERCONFIG'] = generate_sdl_game_controller_config(ctx.controllers)
    return _run_game_command(ctx, cmd, env).returncode

register(Emulator('xroar', launch_xroar, binaries=('xroar',)))
