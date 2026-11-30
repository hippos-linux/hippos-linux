from __future__ import annotations

import zipfile
from pathlib import Path

from emulatorlauncher_shared import (
    _game_bool,
    _game_value,
    LaunchContext,
    _build_game_env,
    _conf_bool,
    _load_es_input_configs,
    _load_hippos_conf,
    _log,
    _pick_es_profile,
    _ra_analog_dpad_mode,
    _ra_binding_value,
    _ra_btn_map_for_ctx,
    _ra_type_suffix,
    _run_game_command,
    _sync_tree,
    _write_unix_settings_file,
    generate_sdl_game_controller_config,
    _require_emulator_bin,
)

from emulatorlauncher_retroarch import _RA_AXIS_MAP, _RA_DPAD_MAP
from HipposPaths import BIOS, CONFIGS, LOGS, SAVES, SCREENSHOTS
from emulatorlauncher_registry import Emulator, register

def _amiberry_floppies_from_rom(rom: Path) -> list[Path]:
    floppies: list[Path] = []
    index_disk = rom.name.rfind('(Disk 1')
    if rom.stem[-1:].isdigit():
        fileprefix = rom.stem[:-1]
        zero_file = rom.with_name(f'{fileprefix}0{rom.suffix}')
        if zero_file.is_file():
            floppies.append(zero_file)
        n = 1
        while (floppy := rom.with_name(f'{fileprefix}{n}{rom.suffix}')).is_file():
            floppies.append(floppy)
            n += 1
    elif index_disk != -1:
        floppies.append(rom)
        prefix = rom.name[0:index_disk + 6]
        postfix = rom.name[index_disk + 7:]
        n = 2
        while (floppy := rom.with_name(f'{prefix}{n}{postfix}')).is_file():
            floppies.append(floppy)
            n += 1
    else:
        return [rom]
    return floppies

def _write_amiberry_retroarch_config(ctx: LaunchContext) -> None:
    AMIBERRY_RETROARCH_DIR.mkdir(parents=True, exist_ok=True)
    AMIBERRY_INPUTS_DIR.mkdir(parents=True, exist_ok=True)

    profiles = _load_es_input_configs()
    lines: list[str] = []

    for ctrl in ctx.controllers:
        profile = _pick_es_profile(profiles, ctrl)
        if profile is None:
            continue
        n       = ctrl.player
        system  = ctx.system
        core    = ctx.core or ''
        btn_map = _ra_btn_map_for_ctx(profile, system, core, '')

        lines.append(f'input_player{n}_joypad_index = "{ctrl.index}"')

        for es_name, ra_name in btn_map.items():
            binding = profile.inputs.get(es_name)
            if binding is None:
                continue
            suffix = _ra_type_suffix(binding)
            lines.append(f'input_player{n}_{ra_name}_{suffix} = "{_ra_binding_value(binding)}"')

        for es_name, ra_dpad in _RA_DPAD_MAP:
            binding = profile.inputs.get(es_name)
            if binding is None:
                continue
            suffix = _ra_type_suffix(binding)
            lines.append(f'input_player{n}_{ra_dpad}_{suffix} = "{_ra_binding_value(binding)}"')

        for es_name, ra_base in _RA_AXIS_MAP:
            binding = profile.inputs.get(es_name)
            if binding is None or binding.type != 'axis':
                continue
            primary_sign  = '-' if binding.value < 0 else '+'
            opposite_sign = '+' if primary_sign == '-' else '-'
            lines.append(f'input_player{n}_{ra_base}_minus_axis = "{primary_sign}{binding.code}"')
            lines.append(f'input_player{n}_{ra_base}_plus_axis = "{opposite_sign}{binding.code}"')

        lines.append(f'input_player{n}_analog_dpad_mode = "{_ra_analog_dpad_mode(profile, system)}"')

    overlay_text = '\n'.join(lines) + '\n'
    AMIBERRY_OVERLAY_CFG.write_text(overlay_text, encoding='utf-8')

    for ctrl in ctx.controllers:
        padfilename = ctrl.name.replace('/', '')
        per_pad_cfg = AMIBERRY_INPUTS_DIR / f'{padfilename}.cfg'
        n = ctrl.player
        pad_lines = [
            line.replace(f'input_player{n}_', 'input_player_')
            for line in overlay_text.splitlines()
            if f'input_player{n}_' in line
        ]
        per_pad_cfg.write_text('\n'.join(pad_lines) + '\n', encoding='utf-8')

def launch_amiberry(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('amiberry')
    conf = _load_hippos_conf()
    rom_type = _amiberry_rom_type(ctx.rom)

    for path in (AMIBERRY_CONFIG_DIR, AMIBERRY_RETROARCH_DIR, AMIBERRY_INPUTS_DIR):
        path.mkdir(parents=True, exist_ok=True)
    _sync_tree(bin_path.parent.parent / 'share' / 'amiberry' / 'whdboot', AMIBERRY_WHDBOOT_DIR)
    AMIBERRY_SAVES_DIR.mkdir(parents=True, exist_ok=True)
    AMIBERRY_BIOS_DIR.mkdir(parents=True, exist_ok=True)

    _write_unix_settings_file(AMIBERRY_CONF, [
        ('default_quit_key', 'F9'),
        ('default_open_gui_key', 'F8'),
        ('saveimage_dir', AMIBERRY_SAVES_DIR),
        ('savestate_dir', AMIBERRY_SAVES_DIR),
        ('screenshot_dir', AMIBERRY_SCREENSHOTS_DIR),
        ('nvram_dir', AMIBERRY_SAVES_DIR / 'nvram'),
        ('rom_path', AMIBERRY_BIOS_DIR),
        ('whdboot_path', AMIBERRY_WHDBOOT_DIR),
        ('logfile_path', AMIBERRY_LOG_FILE),
        ('controllers_path', AMIBERRY_INPUTS_DIR),
        ('retroarch_config', AMIBERRY_OVERLAY_CFG),
        ('default_vkbd_enabled', '1' if _game_bool(conf, ctx, 'amiberry_virtual_keyboard', False) else '0'),
        ('default_vkbd_hires', '1' if _game_bool(conf, ctx, 'amiberry_hires_keyboard', False) else '0'),
        ('default_vkbd_transparency', _game_value(conf, ctx, 'amiberry_vkbd_transparency', '60')),
        ('default_vkbd_language', _game_value(conf, ctx, 'amiberry_vkbd_language', 'US')),
        ('default_vkbd_toggle', 'leftstick'),
        ('default_fullscreen_mode', '2'),
        ('write_logfile', 'yes'),
    ])
    _write_amiberry_retroarch_config(ctx)

    db_path = AMIBERRY_INPUTS_DIR / 'gamecontrollerdb.txt'
    db_path.write_text(generate_sdl_game_controller_config(ctx.controllers))

    commandArray: list[str | Path] = [str(bin_path)]
    if rom_type != 'WHDL':
        commandArray += ['--model', ctx.core]
    if rom_type == 'WHDL':
        commandArray += ['--autoload', ctx.rom]
    elif rom_type == 'HDF':
        commandArray += ['-s', f'hardfile2=rw,DH0:{ctx.rom},32,1,2,512,0,,uae0', '-s', f'uaehf0=hdf,rw,DH0:{ctx.rom},32,1,2,512,0,,uae0']
    elif rom_type == 'UAE':
        commandArray += ['-f', ctx.rom]
    elif rom_type == 'CD':
        commandArray += ['--cdimage', ctx.rom]
    elif rom_type == 'DISK':
        for n, img in enumerate(_amiberry_floppies_from_rom(ctx.rom)[:4]):
            commandArray += [f'-{n}', img]
        commandArray += ['-s', f'amiberry.floppy_path={ctx.rom.parent}']

    if ctx.controllers:
        for pad in ctx.controllers:
            padfilename = pad.name.replace('/', '')
            if pad.player == 1:
                commandArray += ['-s', f'joyport1_friendlyname={padfilename}']
                if rom_type == 'CD':
                    commandArray += ['-s', 'joyport1_mode=cd32joy']
            if pad.player == 2:
                commandArray += ['-s', f'joyport0_friendlyname={padfilename}']
        commandArray += ['-s', 'joyport2=']
    else:
        commandArray += ['-s', 'joyport2=']

    commandArray += ['-s', f'gfx_flickerfixer={"true" if _conf_bool(conf, "amiberry_flickerfixer", False) else "false"}']
    commandArray += ['-s', f'amiberry.gfx_auto_height={"true" if _conf_bool(conf, "amiberry_auto_height", False) else "false"}']
    commandArray += ['-s', f'gfx_linemode={_game_value(conf, ctx, "amiberry_linemode", "double")}']
    commandArray += ['-s', f'gfx_resolution={_game_value(conf, ctx, "amiberry_resolution", "hires")}']

    match _game_value(conf, ctx, 'amiberry_scalingmethod', ''):
        case 'smooth':
            commandArray += ['-s', 'gfx_lores_mode=true', '-s', 'amiberry.scaling_method=1']
        case 'pixelated':
            commandArray += ['-s', 'gfx_lores_mode=true', '-s', 'amiberry.scaling_method=0']
        case _:
            commandArray += ['-s', 'gfx_lores_mode=false', '-s', 'amiberry.scaling_method=-1']

    commandArray += ['-s', 'gfx_center_vertical=smart', '-s', 'sound_max_buff=4096', '-s', 'sound_frequency=48000', '-G']

    _log = __import__('logging').getLogger('hippos.emulatorlauncher')
    _log.info("Launching Amiberry: %s", ' '.join(map(str, commandArray)))
    env = _build_game_env(conf, ctx)
    env.update({
        'AMIBERRY_HOME_DIR': str(AMIBERRY_CONFIG_DIR),
        'AMIBERRY_CONFIG_DIR': str(AMIBERRY_CONFIG_DIR),
        'XDG_DATA_HOME': str(CONFIGS),
        'XDG_CONFIG_HOME': str(CONFIGS),
        'SDL_GAMECONTROLLERCONFIG': generate_sdl_game_controller_config(ctx.controllers),
        'SDL_JOYSTICK_HIDAPI': '0',
    })
    result = _run_game_command(ctx, commandArray, env)
    return result.returncode

AMIBERRY_CONFIG_DIR = CONFIGS / 'amiberry'
AMIBERRY_CONF = AMIBERRY_CONFIG_DIR / 'amiberry.conf'
AMIBERRY_RETROARCH_DIR = AMIBERRY_CONFIG_DIR / 'retroarch'
AMIBERRY_OVERLAY_CFG = AMIBERRY_RETROARCH_DIR / 'overlay.cfg'
AMIBERRY_INPUTS_DIR = AMIBERRY_RETROARCH_DIR / 'inputs'
AMIBERRY_WHDBOOT_DIR = AMIBERRY_CONFIG_DIR / 'whdboot'
AMIBERRY_SAVES_DIR = SAVES / 'amiga'
AMIBERRY_SCREENSHOTS_DIR = SCREENSHOTS
AMIBERRY_BIOS_DIR = BIOS / 'amiga'
AMIBERRY_LOG_FILE = LOGS / 'amiberry.log'

def _amiberry_rom_type(rom: Path) -> str:
    extension = rom.suffix[1:].lower()
    if extension == 'lha':
        return 'WHDL'
    if extension == 'hdf':
        return 'HDF'
    if extension == 'uae':
        return 'UAE'
    if extension in ('iso', 'cue', 'chd'):
        return 'CD'
    if extension in ('adf', 'ipf'):
        return 'DISK'
    if extension == 'zip':
        try:
            with zipfile.ZipFile(rom) as zipf:
                for zipfilename in zipf.namelist():
                    if '/' in zipfilename:
                        continue
                    inner_ext = Path(zipfilename).suffix[1:].lower()
                    if inner_ext == 'info':
                        return 'WHDL'
                    if inner_ext == 'lha':
                        return 'UNKNOWN'
                    if inner_ext in ('adf', 'ipf'):
                        return 'DISK'
                    if inner_ext == 'uae':
                        return 'UAE'
        except Exception as exc:
            _log.warning("Could not inspect Amiberry zip %s: %s", rom, exc)
    return 'UNKNOWN'

register(Emulator('amiberry', launch_amiberry, binaries=('amiberry',)))
