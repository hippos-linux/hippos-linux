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

def launch_theforceengine(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('theforceengine')

    cfg_dir = CONFIGS / 'theforceengine'
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (SAVES / ctx.system).mkdir(parents=True, exist_ok=True)

    cfg_file = cfg_dir / 'settings.ini'
    parser = _new_ini_parser()
    if cfg_file.exists():
        parser.read(cfg_file)
    _ensure_section(parser, 'Window')
    parser.set('Window', 'fullscreen', 'true')
    with cfg_file.open('w') as f:
        parser.write(f)

    rom = ctx.rom
    data_dir = str(rom.parent)
    if rom.suffix.lower() == '.tfe' and rom.is_file():
        try:
            first_line = rom.read_text(encoding='utf-8').splitlines()[0].strip()
            if first_line:
                data_dir = str(rom.parent / first_line)
        except Exception:
            pass

    cmd = [str(bin_path), '--config', str(cfg_dir), data_dir]
    conf = _load_hippos_conf()
    env = _build_game_env(conf, ctx)
    return _run_game_command(ctx, cmd, env).returncode

register(Emulator('theforceengine', launch_theforceengine))
