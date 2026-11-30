from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _load_hippos_conf,
    _run_game_command,
    _require_emulator_bin,
)

from HipposPaths import CONFIGS, SAVES
from emulatorlauncher_registry import Emulator, register

def launch_catacombgl(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('catacombgl', 'CatacombGL')

    cfg_dir = CONFIGS / 'CatacombGL'
    cfg_dir.mkdir(parents=True, exist_ok=True)
    saves_dir = SAVES / 'CatacombGL'
    saves_dir.mkdir(parents=True, exist_ok=True)

    cfg_file = cfg_dir / 'CatacombGL.ini'
    existing: dict[str, str] = {}
    if cfg_file.exists():
        for line in cfg_file.read_text(encoding='utf-8').splitlines():
            if '=' in line:
                k, _, v = line.partition('=')
                existing[k.strip()] = v.strip()
    existing['screenmode'] = 'fullscreen'
    cfg_file.write_text(
        '\n'.join(f'{k}={v}' for k, v in existing.items()) + '\n',
        encoding='utf-8',
    )

    cmd = [str(bin_path), '--savedir', str(saves_dir)]
    conf = _load_hippos_conf()
    env = _build_game_env(conf, ctx)
    return _run_game_command(ctx, cmd, env, cwd=ctx.rom.parent if ctx.rom.is_file() else ctx.rom).returncode

register(Emulator('catacombgl', launch_catacombgl))
