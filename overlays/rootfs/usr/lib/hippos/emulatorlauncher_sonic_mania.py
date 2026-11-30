from __future__ import annotations

from pathlib import Path

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _load_hippos_conf,
    _run_game_command,
    _require_emulator_bin,
)

from emulatorlauncher_sonicretro import _write_ini
from emulatorlauncher_registry import Emulator, register

def _link_into(folder: Path, target: Path) -> Path:
    link = folder / target.name
    if not (link.is_symlink() and link.readlink() == target):
        link.unlink(missing_ok=True)
        link.symlink_to(target)
    return link

def launch_sonic_mania(ctx: LaunchContext) -> int:
    binary = _require_emulator_bin('sonic-mania')
    game_dir = ctx.rom if ctx.rom.is_dir() else ctx.rom.parent
    _write_ini(game_dir / 'Settings.ini', {'Video': {'windowed': 'n', 'border': 'n'}})

    mods_dir = game_dir / 'mods'
    mods_dir.mkdir(exist_ok=True)
    _link_into(mods_dir, binary.parent.parent / 'share' / 'mods' / 'GLShaders')
    _write_ini(mods_dir / 'modconfig.ini', {'Mods': {'GLShaders': 'y'}})

    conf = _load_hippos_conf()
    env = _build_game_env(conf, ctx)
    return _run_game_command(ctx, [str(binary)], env, cwd=game_dir).returncode

register(Emulator('sonic-mania', launch_sonic_mania, writes_to_rom=True))
