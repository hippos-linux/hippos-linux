from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _require_emulator_bin,
    _run_game_command,
    _load_effective_hippos_conf,
    _read_toml,
    _write_toml,
)

from HipposPaths import BIOS, CONFIGS, SAVES
from emulatorlauncher_registry import Emulator, register

def launch_nanoboyadvance(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('nanoboyadvance')

    toml_file = CONFIGS / 'NanoBoyAdvance' / 'config.toml'
    saves_dir = SAVES / 'nanoboyadvance'
    saves_dir.mkdir(parents=True, exist_ok=True)
    config = _read_toml(toml_file)
    config.setdefault('general', {}).update(bios_path=str(BIOS / 'gba_bios.bin'), save_folder=str(saves_dir))
    config.setdefault('window', {}).update(fullscreen=True, fullscreen_show_menu=False,
                                           pause_emulator_when_inactive=False)
    toml_file.parent.mkdir(parents=True, exist_ok=True)
    _write_toml(toml_file, config)

    conf = _load_effective_hippos_conf()
    env = _build_game_env(conf, ctx)
    env['XDG_CONFIG_HOME'] = str(CONFIGS)
    return _run_game_command(ctx, [str(bin_path), str(ctx.rom)], env).returncode

register(Emulator('nanoboyadvance', launch_nanoboyadvance))
