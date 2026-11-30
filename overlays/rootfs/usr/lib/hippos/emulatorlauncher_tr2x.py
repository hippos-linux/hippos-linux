from __future__ import annotations

import json

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _load_hippos_conf,
    _run_game_command,
    _require_emulator_bin,
)

from HipposPaths import SAVES
from emulatorlauncher_registry import Emulator, register

def launch_tr2x(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('tr2x')

    rom_dir = ctx.rom if ctx.rom.is_dir() else ctx.rom.parent
    rom_dir.mkdir(parents=True, exist_ok=True)
    (SAVES / ctx.system).mkdir(parents=True, exist_ok=True)

    cfg_dir = rom_dir / 'cfg'
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg_file = cfg_dir / 'TR2X.json5'

    data: dict = {}
    if cfg_file.exists():
        try:
            data = json.loads(cfg_file.read_text(encoding='utf-8'))
        except Exception:
            pass
    data['is_fullscreen'] = True
    cfg_file.write_text(json.dumps(data, indent=2), encoding='utf-8')

    cmd = [str(bin_path)]
    conf = _load_hippos_conf()
    env = _build_game_env(conf, ctx)
    return _run_game_command(ctx, cmd, env, cwd=rom_dir).returncode

register(Emulator('tr2x', launch_tr2x))
