from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _ensure_section,
    _require_emulator_bin,
    _new_ini_parser,
    _run_game_command,
    _load_effective_hippos_conf,
)

from HipposPaths import CONFIGS
from emulatorlauncher_registry import Emulator, register

def launch_snes9x(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('snes9x')

    cfg_file = CONFIGS / 'snes9x' / 'snes9x-qt.conf'
    cfg_file.parent.mkdir(parents=True, exist_ok=True)
    parser = _new_ini_parser()
    if cfg_file.exists():
        parser.read(cfg_file)
    _ensure_section(parser, '%General')
    parser.set('%General', 'FullscreenOnOpen', 'true')
    with cfg_file.open('w') as f:
        parser.write(f, space_around_delimiters=False)

    conf = _load_effective_hippos_conf()
    env = _build_game_env(conf, ctx)
    return _run_game_command(ctx, [str(bin_path), str(ctx.rom)], env).returncode

register(Emulator('snes9x', launch_snes9x))
