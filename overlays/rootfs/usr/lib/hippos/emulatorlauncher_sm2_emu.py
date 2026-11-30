from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _require_emulator_bin,
    _log,
    _run_game_command,
    _load_effective_hippos_conf,
)

from HipposPaths import USERDATA
from emulatorlauncher_registry import Emulator, register

KEISHO_RENAMED_DIRS = (
    (USERDATA / '.config' / 'sm2-emu', USERDATA / '.config' / 'keisho'),
    (USERDATA / '.local' / 'share' / 'sm2-emu', USERDATA / '.local' / 'share' / 'keisho'),
)

def _move_sm2emu_dirs_to_keisho() -> None:
    for old, new in KEISHO_RENAMED_DIRS:
        if old.is_dir() and not new.exists():
            old.rename(new)
            _log.info("sm2-emu: moved %s to %s", old, new)
    old_ini = USERDATA / '.config' / 'keisho' / 'sm2-emu.ini'
    new_ini = old_ini.with_name('keisho.ini')
    if old_ini.is_file() and not new_ini.exists():
        old_ini.rename(new_ini)

def launch_sm2emu(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('sm2-emu')
    if bin_path.name == 'keisho':
        _move_sm2emu_dirs_to_keisho()

    conf = _load_effective_hippos_conf()
    env = _build_game_env(conf, ctx)
    return _run_game_command(
        ctx, [str(bin_path), '--graphics-backend', 'opengl', str(ctx.rom)],
        env,
    ).returncode

register(Emulator('sm2-emu', launch_sm2emu, binaries=('keisho', 'sm2-emu')))
