from __future__ import annotations

import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

from emulatorlauncher_shared import (
    ControllerInfo,
    LaunchContext,
    _build_game_env,
    _require_emulator_bin,
    _load_es_input_configs,
    _load_hippos_conf,
    _pick_es_profile,
    _run_game_command,
)

from HipposPaths import BIOS, CONFIGS, SAVES, SCREENSHOTS
from emulatorlauncher_registry import Emulator, register

_OPENMSX_MACHINES = {
    'msx1':       'Boosted_MSX2_EN',
    'msx2':       'Boosted_MSX2_EN',
    'msx2+':      'Boosted_MSX2+_JP',
    'msxturbor':  'Boosted_MSXturboR_with_IDE',
    'colecovision': 'ColecoVision_SGM',
    'spectravideo': 'Spectravideo_SVI-328',
}

_OPENMSX_LASERDISC_MACHINE = 'Pioneer_PX-7'

_OPENMSX_MEDIA_EXTS = {
    '.rom': '-cart', '.ri': '-cart', '.mx1': '-cart', '.mx2': '-cart',
    '.col': '-cart',
    '.dsk': '-diska', '.dmk': '-diska',
    '.cas': '-cassetteplayer',
    '.ogv': '-laserdisc',
}

def _openmsx_write_settings(cfg_dir: Path, system_share: Path, controllers: list[ControllerInfo]) -> Path:
    share_dir = cfg_dir / 'share'
    share_dir.mkdir(parents=True, exist_ok=True)

    settings_file = share_dir / 'settings.xml'
    root = ET.Element('settings')
    values_el = ET.SubElement(root, 'settings')

    def _setting(name: str, value: str) -> None:
        el = ET.SubElement(values_el, 'setting', id=name)
        el.text = value

    _setting('fullspeedwhenloading', 'true')
    _setting('save_settings_on_exit', 'false')
    _setting('__filepool', ' '.join((
        f'{{-path {BIOS}/Machines -types system_rom}}',
        f'{{-path {BIOS}/openmsx -types system_rom}}',
        f'{{-path {system_share}/systemroms -types system_rom}}',
        f'{{-path {share_dir}/software -types {{rom disk tape}}}}',
    )))

    bindings_el = ET.SubElement(root, 'bindings')
    for key, cmd in (
        ('keyb F6', 'cycle videosource'),
        ('keyb F5', f'screenshot -prefix {SCREENSHOTS}/'),
    ):
        bind_el = ET.SubElement(bindings_el, 'bind')
        bind_el.set('key', key)
        bind_el.text = cmd

    ET.indent(root, space='  ')
    settings_file.write_text(
        '<?xml version="1.0"?>\n'
        "<!DOCTYPE settings SYSTEM 'settings.dtd'>\n"
        + ET.tostring(root, encoding='unicode') + '\n',
        encoding='utf-8',
    )

    script_file = share_dir / 'script.tcl'
    profiles = _load_es_input_configs()
    lines = ['# -= Controller config =-']
    joy_ports = ['joyporta', 'joyportb']
    for i, ctrl in enumerate(controllers[:2]):
        joy_num = i + 1
        port    = joy_ports[i]
        lines.append(f'plug {port} joystick{joy_num}')
        lines.append(f'dict set joystick{joy_num}_config LEFT  {{-axis0 L_hat0}}')
        lines.append(f'dict set joystick{joy_num}_config RIGHT {{+axis0 R_hat0}}')
        lines.append(f'dict set joystick{joy_num}_config UP    {{-axis1 U_hat0}}')
        lines.append(f'dict set joystick{joy_num}_config DOWN  {{+axis1 D_hat0}}')

        profile = _pick_es_profile(profiles, ctrl)
        if profile is not None:
            for es_name, tcl_cmd in (
                ('y',        f'"keymatrixdown 6 0x40"'),
                ('x',        f'"keymatrixdown 6 0x80"'),
                ('pagedown', None),
                ('select',   f'"toggle pause"'),
                ('start',    f'"main_menu_toggle"'),
                ('l3',       f'"toggle_osd_keyboard"'),
                ('r3',       f'"toggle console"'),
            ):
                binding = profile.inputs.get(es_name)
                if binding is None or binding.type != 'button':
                    continue
                if es_name == 'pagedown':
                    lines.append(f'bind "joy{joy_num} button{binding.code} up"   "set fastforward off"')
                    lines.append(f'bind "joy{joy_num} button{binding.code} down" "set fastforward on"')
                else:
                    lines.append(f'bind "joy{joy_num} button{binding.code} down" {tcl_cmd}')

    script_file.write_text('\n'.join(lines) + '\n')
    return share_dir

def launch_openmsx(ctx: LaunchContext) -> int:
    conf = _load_hippos_conf()
    rom  = ctx.rom
    cfg_dir   = CONFIGS / 'openmsx'
    saves_dir = SAVES / ctx.system
    cfg_dir.mkdir(parents=True, exist_ok=True)
    saves_dir.mkdir(parents=True, exist_ok=True)

    bin_path = _require_emulator_bin('openmsx')

    system_share = bin_path.parent.parent / 'share'
    share_dir = _openmsx_write_settings(cfg_dir, system_share, ctx.controllers)

    machine = _OPENMSX_MACHINES.get(ctx.system, 'Boosted_MSX2_EN')

    if rom.suffix.lower() == '.zip' and zipfile.is_zipfile(rom):
        tmp = Path('/tmp/openmsx') / rom.stem
        tmp.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(rom) as z:
            z.extractall(tmp)
        candidates = list(tmp.iterdir())
        if candidates:
            rom = candidates[0]

    media_flag = _OPENMSX_MEDIA_EXTS.get(rom.suffix.lower(), '-cart')
    if media_flag == '-laserdisc':
        machine = _OPENMSX_LASERDISC_MACHINE

    cmd = [
        str(bin_path),
        '-machine', machine,
        media_flag, str(rom),
        '-script',  str(share_dir / 'script.tcl'),
    ]

    env = _build_game_env(conf, ctx)
    env['OPENMSX_HOME'] = str(cfg_dir)
    env['OPENMSX_SYSTEM_DATA'] = str(system_share)
    return _run_game_command(ctx, cmd, env).returncode

register(Emulator('openmsx', launch_openmsx, binaries=('openmsx',)))
