from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _ensure_section,
    _load_hippos_conf,
    _new_ini_parser,
    _run_game_command,
    _require_emulator_bin,
)

from HipposPaths import CONFIGS, SAVES
from emulatorlauncher_registry import Emulator, register

def launch_eduke32(ctx: LaunchContext) -> int:
    core = ctx.core or ctx.emulator
    bin_path = _require_emulator_bin(core, ctx.emulator)

    cfg_dir = CONFIGS / core
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (SAVES / ctx.system).mkdir(parents=True, exist_ok=True)

    cfg_file = cfg_dir / f'{core}.cfg'
    parser = _new_ini_parser()
    if cfg_file.exists():
        parser.read(cfg_file)
    _ensure_section(parser, 'Screen Setup')
    parser.set('Screen Setup', 'ScreenMode', '1')
    with cfg_file.open('w') as f:
        parser.write(f)

    rom = ctx.rom
    if core == 'fury':
        cmd = [str(bin_path), '-cfg', str(cfg_file), '-gamegrp', rom.name, '-j', str(rom.parent)]
    else:
        cmd = [str(bin_path), '-cfg', str(cfg_file), '-j', str(rom.parent if rom.suffix else rom)]

    conf = _load_hippos_conf()
    env = _build_game_env(conf, ctx)
    return _run_game_command(ctx, cmd, env).returncode

register(Emulator('eduke32', launch_eduke32))
register(Emulator('fury', launch_eduke32))
