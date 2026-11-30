from __future__ import annotations

import shutil
from pathlib import Path

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _require_emulator_bin,
    _load_hippos_conf,
    _run_game_command,
)

from HipposPaths import BIOS, CONFIGS, SAVES
from emulatorlauncher_registry import Emulator, register

_HYPSEUS_SHARE_DIR = Path('/usr/share/hypseus-singe')
_DAPHNE_ROM_DIR    = BIOS / 'daphne'
_SINGE_ROM_DIR     = BIOS / 'singe'

def launch_hypseus_singe(ctx: LaunchContext) -> int:
    conf    = _load_hippos_conf()
    rom     = ctx.rom
    cfg_dir = CONFIGS / 'hypseus-singe'
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (SAVES / ctx.system).mkdir(parents=True, exist_ok=True)

    bin_path = _require_emulator_bin('hypseus', 'hypseus-singe')

    gamepad_ini = _HYPSEUS_SHARE_DIR / 'hypinput_gamepad.ini'
    target_ini  = cfg_dir / 'hypinput.ini'
    if gamepad_ini.exists() and not target_ini.exists():
        shutil.copyfile(gamepad_ini, target_ini)
    custom_ini = cfg_dir / 'custom.ini'
    if target_ini.exists() and not custom_ini.exists():
        shutil.copyfile(target_ini, custom_ini)

    rom_dir  = rom if rom.is_dir() else rom.parent
    rom_name = rom_dir.name
    txt_file = next(rom_dir.glob('*.txt'), None)
    singe_file = rom_dir / f'{rom_name}.singe'
    zip_file   = rom_dir / f'{rom_name}.zip'

    keymapfile = 'custom.ini' if custom_ini.exists() else (target_ini.name if target_ini.exists() else None)

    is_singe = ctx.system == 'singe' or singe_file.exists() or zip_file.exists()

    if is_singe:
        if zip_file.exists():
            cmd = [str(bin_path), 'singe', 'vldp', '-retropath',
                   '-framefile', str(txt_file), '-zlua', str(zip_file)]
        else:
            cmd = [str(bin_path), 'singe', 'vldp', '-retropath',
                   '-framefile', str(txt_file), '-script', str(singe_file)]
        cmd += ['-fullscreen', '-gamepad',
                '-datadir', str(cfg_dir), '-singedir', str(_SINGE_ROM_DIR),
                '-romdir', str(_SINGE_ROM_DIR), '-homedir', str(cfg_dir)]
    else:
        cmd = [str(bin_path), rom_name, 'vldp',
               '-framefile', str(txt_file),
               '-fullscreen', '-fastboot', '-gamepad',
               '-datadir', str(cfg_dir), '-romdir', str(_DAPHNE_ROM_DIR),
               '-homedir', str(cfg_dir)]

    if keymapfile:
        cmd += ['-keymapfile', keymapfile]

    env = _build_game_env(conf, ctx)
    return _run_game_command(ctx, cmd, env, cwd=cfg_dir).returncode

register(Emulator('hypseus-singe', launch_hypseus_singe, binaries=('hypseus',)))
