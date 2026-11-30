from __future__ import annotations

import configparser
from pathlib import Path
from typing import Optional

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _conf_value,
    _require_emulator_bin,
    _load_es_input_configs,
    _load_hippos_conf,
    _pick_es_profile,
    _run_game_command,
)

from HipposPaths import BIOS, CONFIGS, SAVES
from emulatorlauncher_registry import Emulator, register

_HATARI_MACHINES = {'st', 'ste', 'megaste', 'tt', 'falcon'}
_HATARI_EXTS_FLOPPY = {'.st', '.msa', '.stx', '.dim', '.ipf'}
_HATARI_EXTS_HDD    = {'.hd', '.hdv', '.gem', '.sh3'}
_HATARI_EXTS_ACSI   = {'.img', '.vhd'}

def _hatari_find_tos(machine: str) -> Optional[Path]:
    bios_dir = BIOS
    patterns = ['tos*.img', 'tos*.rom', 'TOS*.img', 'TOS*.ROM', '*.img', '*.rom']
    for pat in patterns:
        for candidate in sorted(bios_dir.glob(pat)):
            return candidate
    return None

def launch_hatari(ctx: LaunchContext) -> int:
    conf = _load_hippos_conf()
    rom  = ctx.rom
    (SAVES / ctx.system).mkdir(parents=True, exist_ok=True)

    bin_path = _require_emulator_bin('hatari')

    machine = _conf_value(conf, 'hatari.machine', 'st')
    if machine not in _HATARI_MACHINES:
        machine = 'st'

    cfg_dir  = CONFIGS / 'hatari'
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg_file = cfg_dir / 'hatari.cfg'

    parser = configparser.ConfigParser(strict=False, interpolation=None)
    parser.optionxform = str
    if cfg_file.exists():
        parser.read(str(cfg_file))

    profiles = _load_es_input_configs()

    for i in range(1, 6):
        section = f'Joystick{i}'
        if parser.has_section(section):
            parser.set(section, 'nJoyId',        '-1')
            parser.set(section, 'nJoystickMode', '0')

    for ctrl in ctx.controllers[:5]:
        profile = _pick_es_profile(profiles, ctrl)
        section = f'Joystick{ctrl.player}'
        if not parser.has_section(section):
            parser.add_section(section)
        parser.set(section, 'nJoyId',        str(ctrl.index))
        parser.set(section, 'nJoystickMode', '1')

        _pad_map = {'y': 'nButton1', 'b': 'nButton2', 'a': 'nButton3'}
        _defaults = {'nButton1': '0', 'nButton2': '1', 'nButton3': '2'}
        if profile is not None:
            for es_name, cfg_key in _pad_map.items():
                binding = profile.inputs.get(es_name)
                parser.set(section, cfg_key,
                            str(binding.code) if binding and binding.type == 'button'
                            else _defaults[cfg_key])
        else:
            for cfg_key, default in _defaults.items():
                parser.set(section, cfg_key, default)

    if not parser.has_section('Log'):
        parser.add_section('Log')
    parser.set('Log', 'bConfirmQuit', 'FALSE')

    with cfg_file.open('w') as f:
        parser.write(f)

    cmd = [str(bin_path), '--fullscreen', '--machine', machine]

    tos = _hatari_find_tos(machine)
    if tos:
        cmd += ['--tos', str(tos)]

    cmd += ['--configfile', str(cfg_file)]

    ext = rom.suffix.lower()
    if ext in _HATARI_EXTS_FLOPPY:
        cmd += ['--disk-a', str(rom), '--drive-b', 'off']
    elif ext in _HATARI_EXTS_HDD:
        cmd += ['--harddrive', str(rom)]
    elif ext in _HATARI_EXTS_ACSI:
        cmd += ['--acsi', str(rom)]
    else:
        cmd.append(str(rom))

    env = _build_game_env(conf, ctx)
    return _run_game_command(ctx, cmd, env).returncode

register(Emulator('hatari', launch_hatari, binaries=('hatari',)))
