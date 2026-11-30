from __future__ import annotations

import configparser
from typing import Optional
from pathlib import Path

from emulatorlauncher_shared import (
    _game_bool,
    ESBinding,
    ESControllerProfile,
    LaunchContext,
    _build_game_env,
    _conf_bool,
    _conf_value,
    _display_resolution_from_conf,
    _ensure_section,
    _find_executable,
    _load_es_input_configs,
    _load_hippos_conf,
    _log,
    _new_ini_parser,
    _pick_es_profile,
    _run_game_command,
    _sync_tree,
    generate_sdl_game_controller_config,
    _require_emulator_bin,
)

from HipposPaths import CONFIGS, SAVES, USERDATA
from emulatorlauncher_registry import Emulator, register

def launch_steam(ctx: LaunchContext) -> int:
    game_id = ''
    big_picture = ctx.rom.name == 'Steam.steam'
    if not big_picture:
        try:
            game_id = ctx.rom.read_text(encoding='utf-8').strip()
        except OSError as exc:
            __import__('logging').getLogger('hippos.emulatorlauncher').error("Could not read Steam app id from %s: %s", ctx.rom, exc)
            return 1

    wrapper = Path('/usr/lib/hippos/hippos-steam')
    if not wrapper.exists():
        __import__('logging').getLogger('hippos.emulatorlauncher').error("Steam wrapper not found: %s", wrapper)
        return 1

    conf = _load_hippos_conf()
    env = _build_game_env(conf, ctx)

    cmd = [str(wrapper)]
    if big_picture:
        cmd.append('--big-picture')
    if game_id:
        cmd.extend(['-applaunch', game_id])

    _log = __import__('logging').getLogger('hippos.emulatorlauncher')
    _log.info("Launching Steam: %s", ' '.join(cmd))
    result = _run_game_command(ctx, cmd, env)
    return result.returncode

def launch_wine(ctx: LaunchContext) -> int:
    wrapper = Path('/usr/lib/hippos/hippos-wine')
    if not wrapper.exists():
        __import__('logging').getLogger('hippos.emulatorlauncher').error("Wine wrapper not found: %s", wrapper)
        return 1

    mode = 'play'
    if ctx.system == 'windows_installers':
        ext = ctx.rom.suffix.lower().lstrip('.')
        if ext not in ('exe', 'iso', 'msi'):
            __import__('logging').getLogger('hippos.emulatorlauncher').error("Unsupported Windows installer type: %s", ctx.rom)
            return 1
        mode = 'install'

    conf = _load_hippos_conf()
    env = _build_game_env(conf, ctx)
    if ctx.core and ctx.core not in ('wine', 'wine-default'):
        env['HIPPOS_RUNNER'] = ctx.core
    if mode == 'play':
        language = _conf_value(conf, 'system.language', 'en_US')
        env['LANG'] = env['LC_ALL'] = f'{language}.UTF-8'
        if _game_bool(conf, ctx, 'sdl_config', True):
            env['SDL_GAMECONTROLLERCONFIG'] = generate_sdl_game_controller_config(ctx.controllers)
            env['SDL_JOYSTICK_HIDAPI'] = '0'
        if Path('/var/tmp/hippos-nvidia.prime').exists():
            for name in ('__NV_PRIME_RENDER_OFFLOAD', '__VK_LAYER_NV_optimus', '__GLX_VENDOR_LIBRARY_NAME'):
                env.pop(name, None)
            env['VK_ICD_FILENAMES'] = '/usr/share/vulkan/icd.d/nvidia_icd.x86_64.json:/usr/share/vulkan/icd.d/nvidia_icd.i686.json'
    cmd = [str(wrapper), ctx.system, mode, str(ctx.rom)]
    __import__('logging').getLogger('hippos.emulatorlauncher').info("Launching Wine: %s", ' '.join(cmd))
    result = _run_game_command(ctx, cmd, env)
    return result.returncode

def launch_linuxloader(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('linuxloader')

    payload_root = bin_path.parent.parent if bin_path.parent.name == 'bin' else bin_path.parent
    LINDBERGH_RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    if payload_root.exists():
        _sync_tree(payload_root, LINDBERGH_RUNTIME_DIR)

    runtime_exec = _find_executable(LINDBERGH_RUNTIME_DIR)
    if runtime_exec is None:
        runtime_exec = bin_path
    if not runtime_exec.exists():
        __import__('logging').getLogger('hippos.emulatorlauncher').error("linuxloader executable not found")
        return 1

    conf = _load_hippos_conf()
    profiles = _load_es_input_configs()
    short_rom = _lindbergh_short_rom_name(ctx.rom)
    controller_mode = _conf_value(conf, 'lindbergh_controller', '2')
    input_mode = 1 if controller_mode == '1' else 2
    game_section = _lindbergh_game_section(short_rom)

    LINDBERGH_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    ini_parser, controls_parser = _lindbergh_write_templates()

    _ensure_section(ini_parser, 'Display')
    _ensure_section(ini_parser, 'Input')
    _ensure_section(ini_parser, 'Emulation')
    _ensure_section(ini_parser, 'Paths')
    _ensure_section(ini_parser, 'Graphics')
    _ensure_section(ini_parser, 'Cursor')
    _ensure_section(ini_parser, 'GameSpecific')
    _ensure_section(ini_parser, 'CrossHairs')
    _ensure_section(ini_parser, 'System')
    _ensure_section(ini_parser, 'Network')
    _ensure_section(ini_parser, 'EVDEV')

    resolution = _display_resolution_from_conf(conf)
    width = str(resolution[0]) if resolution else 'AUTO'
    height = str(resolution[1]) if resolution else 'AUTO'
    ini_parser.set('Display', 'WIDTH', width)
    ini_parser.set('Display', 'HEIGHT', height)
    ini_parser.set('Display', 'FULLSCREEN', 'true')
    ini_parser.set('Display', 'BORDER_ENABLED', 'true' if _conf_bool(conf, 'global.use_guns', False) or ctx.lightgun else 'false')
    ini_parser.set('Display', 'KEEP_ASPECT_RATIO', 'true' if _conf_bool(conf, 'lindbergh_aspect', True) else 'false')
    ini_parser.set('Display', 'HIDE_CURSOR', 'true' if _conf_bool(conf, 'lindbergh_hide_cursor', True) else 'false')
    ini_parser.set('Display', 'BOOST_RENDER_RES', 'true' if _conf_bool(conf, 'lindbergh_boost', False) else 'false')
    ini_parser.set('Input', 'INPUT_MODE', '1' if input_mode == 1 else '2')
    ini_parser.set('Emulation', 'REGION', _conf_value(conf, 'lindbergh_region', 'EX') or 'EX')
    ini_parser.set('Emulation', 'FREEPLAY', 'true' if _conf_bool(conf, 'lindbergh_freeplay', False) else 'false')
    ini_parser.set('Emulation', 'EMULATE_JVS', 'true')
    ini_parser.set('Emulation', 'EMULATE_RIDEBOARD', 'AUTO')
    ini_parser.set('Emulation', 'EMULATE_DRIVEBOARD', 'true' if _conf_bool(conf, 'lindbergh_ffb', True) else 'auto')
    ini_parser.set('Emulation', 'EMULATE_MOTIONBOARD', 'AUTO')
    ini_parser.set('Emulation', 'EMULATE_HW210_CARDREADER', 'true' if _conf_bool(conf, 'lindbergh_card', True) and ('tennis' in short_rom or 'rtuned' in short_rom) else 'false')
    ini_parser.set('Emulation', 'EMULATE_ID_CARD READER', 'true' if _conf_bool(conf, 'lindbergh_card', True) and 'initiad' in short_rom else 'false')
    ini_parser.set('Emulation', 'EMULATE_TOUCHSCREEN', 'true' if 'primevah' in short_rom or 'primehunt' in short_rom else 'AUTO')
    ini_parser.set('Paths', 'SRAM_PATH', f'"{LINDBERGH_SAVES_DIR / f"sram.bin.{short_rom}"}"')
    ini_parser.set('Paths', 'EEPROM_PATH', f'"{LINDBERGH_SAVES_DIR / f"eeprom.bin.{short_rom}"}"')
    ini_parser.set('Paths', 'LIBCG_PATH', '')
    ini_parser.set('Graphics', 'GPU_VENDOR', '0')
    ini_parser.set('Graphics', 'HUMMER_FLICKER_FIX', 'true' if _conf_bool(conf, 'lindbergh_hummer', False) else 'false')
    ini_parser.set('Graphics', 'FPS_LIMITER_ENABLED', 'true' if _conf_bool(conf, 'lindbergh_limit', True) else 'false')
    ini_parser.set('Graphics', 'FPS_TARGET', _conf_value(conf, 'lindbergh_fps', '60.0') or '60.0')
    ini_parser.set('Graphics', 'LGJ_RENDER_WITH_MESA', 'true')
    ini_parser.set('Graphics', 'DISABLE_BUILTIN_FONT', 'true' if _conf_bool(conf, 'lindbergh_disable_font', False) else 'false')
    ini_parser.set('Graphics', 'DISABLE_BUILTIN_LOGOS', 'true' if _conf_bool(conf, 'lindbergh_disable_logos', False) else 'false')
    ini_parser.set('Cursor', 'CUSTOM_CURSOR_ENABLED', 'false')
    ini_parser.set('Cursor', 'CUSTOM_CURSOR', '')
    ini_parser.set('Cursor', 'TOUCH_CURSOR', '')
    ini_parser.set('GameSpecific', 'PRIMEVAL_HUNT_SCREEN_MODE', _conf_value(conf, 'lindbergh_hunt', '1') or '1')
    ini_parser.set('GameSpecific', 'PRIMEVAL_HUNT_TEST_SCREEN_SINGLE', 'true')
    ini_parser.set('GameSpecific', 'SKIP_OUTRUN_CABINET_CHECK', 'true' if _conf_bool(conf, 'lindbergh_cabinet_skip', False) else 'false')
    ini_parser.set('GameSpecific', 'OUTRUN_LENS_GLARE_ENABLED', 'true' if _conf_bool(conf, 'lindbergh_lens', True) else 'false')
    ini_parser.set('GameSpecific', 'MJ4_ENABLED_ALL_THE_TIME', 'false')
    ini_parser.set('GameSpecific', 'CPU_FREQ_GHZ', _conf_value(conf, 'lindbergh_speed', '0.0') or '0.0')
    ini_parser.set('GameSpecific', 'RAMBO_GUNS_SWITCH', 'true' if _conf_bool(conf, 'lindbergh_rambo_switch', False) else 'false')
    ini_parser.set('GameSpecific', 'ID5_CHINESE_LANGUAGE', 'false')
    ini_parser.set('GameSpecific', 'ID_STEERING_REDUCTION_PERCENTAGE', '0.0')
    ini_parser.set('CrossHairs', 'ENABLE_CROSSHAIRS', 'true' if _conf_bool(conf, 'lindbergh_crosshairs', False) or ctx.lightgun else 'false')
    ini_parser.set('CrossHairs', 'P1_CROSSHAIR_PATH', '/usr/bin/lindbergh/crosshairs/p1_crosshair.png' if _conf_bool(conf, 'lindbergh_crosshairs', False) or ctx.lightgun else '')
    ini_parser.set('CrossHairs', 'P2_CROSSHAIR_PATH', '/usr/bin/lindbergh/crosshairs/p2_crosshair.png' if _conf_bool(conf, 'lindbergh_crosshairs', False) or ctx.lightgun else '')
    ini_parser.set('CrossHairs', 'CUSTOM_CROSSHAIRS_WIDTH', '64')
    ini_parser.set('CrossHairs', 'CUSTOM_CROSSHAIRS_HEIGHT', '64')
    ini_parser.set('System', 'DEBUG_MSGS', 'true' if _conf_bool(conf, 'lindbergh_debug', False) else 'false')
    ini_parser.set('System', 'LINDBERGH_COLOUR', 'YELLOW')
    ini_parser.set('Network', 'ENABLE_NETWORK_PATCHES', 'true' if _conf_bool(conf, 'lindbergh_network_patches', True) else 'false')

    _ensure_section(controls_parser, 'Config')
    _ensure_section(controls_parser, 'Common')
    controls_parser.set('Config', 'Steer_DeadZone', '800' if 'initiad' in short_rom else '1000')
    if _conf_bool(conf, 'lindbergh_test', False):
        controls_parser.set('Common', 'Test', 'KEY_T, GC0_BUTTON_A, JOY0_BUTTON_0')
        controls_parser.set('Common', 'P1_Service', 'KEY_S, GC0_BUTTON_DPDOWN, JOY0_HAT0_DOWN')
    else:
        controls_parser.set('Common', 'Test', 'KEY_T')
        controls_parser.set('Common', 'P1_Service', 'KEY_S, JOY0_BUTTON_10, GC0_BUTTON_BACK')

    if input_mode == 2:
        _ensure_section(ini_parser, 'ControllerGUIDs')
        no_player_button = {
            'TEST_BUTTON': True,
            'ANALOGUE_1': True,
            'ANALOGUE_2': True,
            'ANALOGUE_3': True,
            'ANALOGUE_4': True,
            'ANALOGUE_5': True,
            'ANALOGUE_6': True,
            'ANALOGUE_7': True,
            'ANALOGUE_8': True,
        }
        for ctrl in ctx.controllers[:2]:
            profile = _pick_es_profile(profiles, ctrl)
            if profile is None:
                __import__('logging').getLogger('hippos.emulatorlauncher').warning("No ES input profile matched controller %s (%s)", ctrl.name, ctrl.guid)
                continue
            ini_parser.set('ControllerGUIDs', f'P{ctrl.player}_GUID', ctrl.guid or ctrl.device_path or ctrl.name)
            device_type = 'gun' if ctx.lightgun else ('wheel' if ctx.wheel or ctrl.is_wheel else 'pad')
            mapping = _lindbergh_mapping_for_device(short_rom, device_type, ctrl.is_wheel)
            for logical_name, button_name in mapping.items():
                source_name = logical_name
                if source_name not in profile.inputs:
                    if logical_name == 'joystick1right' and 'joystick1left' in profile.inputs:
                        source_name = 'joystick1left'
                    elif logical_name == 'joystick1down' and 'joystick1up' in profile.inputs:
                        source_name = 'joystick1up'
                    elif logical_name == 'joystick2right' and 'joystick2left' in profile.inputs:
                        source_name = 'joystick2left'
                    elif logical_name == 'joystick2down' and 'joystick2up' in profile.inputs:
                        source_name = 'joystick2up'
                binding = profile.inputs.get(source_name)
                if binding is None:
                    continue
                value = _lindbergh_binding_to_value(binding, profile, logical_name)
                if value is None:
                    continue
                target = button_name
                player_target = ctrl.player
                if target.endswith('_ON_PLAYER_2'):
                    target = target[:-12]
                    player_target = 2
                if target == 'COIN' and ctrl.player > 1:
                    continue
                if target in no_player_button:
                    if ctrl.player == 1:
                        ini_parser.set('EVDEV', target, value)
                    continue
                if target.startswith('ANALOGUE_'):
                    if ctrl.player == 1:
                        ini_parser.set('EVDEV', target, value)
                    continue
                ini_parser.set('EVDEV', f'PLAYER_{player_target}_{target}', value)

    LINDBERGH_SAVES_DIR.mkdir(parents=True, exist_ok=True)
    with LINDBERGH_CONFIG_FILE.open('w', encoding='utf-8') as fh:
        ini_parser.write(fh, space_around_delimiters=True)
    with LINDBERGH_CONTROLS_FILE.open('w', encoding='utf-8') as fh:
        controls_parser.write(fh, space_around_delimiters=True)

    cmd: list[str] = [str(runtime_exec), '-c', str(LINDBERGH_CONFIG_FILE), '-o', str(LINDBERGH_CONTROLS_FILE), '-g', str(ctx.rom.parent)]
    if _conf_bool(conf, 'lindbergh_zink', False):
        cmd.append('--zink')
    if _conf_bool(conf, 'lindbergh_test', False):
        cmd.append('-t')
    _log = __import__('logging').getLogger('hippos.emulatorlauncher')
    _log.info("Launching linuxloader: %s", ' '.join(cmd))

    env = _build_game_env(conf, ctx)
    env['HOME'] = str(USERDATA / 'system')
    env['SDL_JOYSTICK_HIDAPI'] = '0'
    env['SDL_AUDIODRIVER'] = 'alsa'
    env['SDL_GAMECONTROLLERCONFIG'] = generate_sdl_game_controller_config(ctx.controllers)
    lib_dir = LINDBERGH_RUNTIME_DIR / 'lib'
    ll_deps = LINDBERGH_RUNTIME_DIR / 'll-deps'
    env['LD_LIBRARY_PATH'] = f'/lib32:/lib32/extralibs:/lib:/usr/lib:{runtime_exec.parent}:{lib_dir}:{ll_deps}:{ctx.rom.parent}'
    env['GST_PLUGIN_SYSTEM_PATH_1_0'] = '/lib32/gstreamer-1.0:/usr/lib/gstreamer-1.0'
    env['GST_REGISTRY_1_0'] = f'{USERDATA}/system/.cache/gstreamer-1.0/registry..bin:{USERDATA}/system/.cache/gstreamer-1.0/registry.x86_64.bin'
    env['LIBGL_DRIVERS_PATH'] = '/lib32/dri:/usr/lib/dri'
    env['SPA_PLUGIN_DIR'] = '/lib32/spa-0.2:/usr/lib/spa-0.2'
    env['PIPEWIRE_MODULE_DIR'] = '/lib32/pipewire-0.3:/usr/lib/pipewire-0.3'
    if _conf_bool(conf, 'lindbergh_zink', False):
        env['MESA_LOADER_DRIVER_OVERRIDE'] = 'zink'
        env['VK_LOADER_LAYERS_DISABLE'] = '~all~'

    result = _run_game_command(ctx, cmd, env, cwd=LINDBERGH_RUNTIME_DIR)
    return result.returncode

LINDBERGH_RUNTIME_DIR = CONFIGS / 'linuxloader'

LINDBERGH_TEMPLATE_DIR = Path('/usr/share/hippos/lindbergh')
LINDBERGH_TEMPLATE_INI = LINDBERGH_TEMPLATE_DIR / 'lindbergh.ini'
LINDBERGH_TEMPLATE_CONTROLS = LINDBERGH_TEMPLATE_DIR / 'controls.ini'
LINDBERGH_CONFIG_DIR = CONFIGS / 'lindbergh'
LINDBERGH_CONFIG_FILE = LINDBERGH_CONFIG_DIR / 'lindbergh.ini'
LINDBERGH_CONTROLS_FILE = LINDBERGH_CONFIG_DIR / 'controls.ini'
LINDBERGH_SAVES_DIR = SAVES / 'lindbergh'

LINDBERGH_PAD_MAPPING: dict[str, str] = {
    'a': 'BUTTON_2',
    'b': 'BUTTON_1',
    'x': 'BUTTON_4',
    'y': 'BUTTON_3',
    'start': 'BUTTON_START',
    'select': 'COIN',
    'up': 'BUTTON_UP',
    'down': 'BUTTON_DOWN',
    'left': 'BUTTON_LEFT',
    'right': 'BUTTON_RIGHT',
    'joystick1up': 'ANALOGUE_2',
    'joystick1left': 'ANALOGUE_1',
    'pageup': 'BUTTON_5',
    'pagedown': 'BUTTON_6',
    'l2': 'BUTTON_7',
    'r2': 'BUTTON_8',
    'l3': 'BUTTON_SERVICE',
}

LINDBERGH_WHEEL_MAPPING: dict[str, str] = {
    'a': 'BUTTON_2',
    'b': 'BUTTON_1',
    'x': 'BUTTON_4',
    'y': 'BUTTON_3',
    'start': 'BUTTON_START',
    'select': 'COIN',
    'left': 'BUTTON_LEFT',
    'right': 'BUTTON_RIGHT',
    'joystick1left': 'ANALOGUE_1',
    'pageup': 'BUTTON_DOWN',
    'pagedown': 'BUTTON_UP',
    'l2': 'ANALOGUE_3',
    'r2': 'ANALOGUE_2',
    'l3': 'BUTTON_SERVICE',
}

LINDBERGH_GUN_MAPPING: dict[str, str] = {
    'a': 'BUTTON_2',
    'b': 'BUTTON_1',
    'x': 'BUTTON_4',
    'y': 'BUTTON_3',
    'start': 'BUTTON_START',
    'select': 'COIN',
    'up': 'BUTTON_UP',
    'down': 'BUTTON_DOWN',
    'left': 'BUTTON_LEFT',
    'right': 'BUTTON_RIGHT',
    'joystick1up': 'ANALOGUE_2',
    'joystick1left': 'ANALOGUE_1',
    'pageup': 'BUTTON_5',
    'pagedown': 'BUTTON_6',
    'l2': 'BUTTON_7',
    'r2': 'BUTTON_8',
    'l3': 'BUTTON_SERVICE',
}

def _lindbergh_short_rom_name(rom: Path) -> str:
    return rom.stem.lower()

def _lindbergh_game_section(short_rom: str) -> str:
    if short_rom.startswith(('outr', 'hummer', 'hdkotr', 'harley', 'rtuned', 'initiad', 'segartv')):
        return 'Driving'
    if short_rom.startswith(('ghostsev', 'hotd4', 'hotdex', 'hotd4sp', 'primevah', 'primehunt', '2spicy', 'letsgoju', 'letsgojua')):
        return 'Shooting'
    if short_rom.startswith('abcli'):
        return 'ABC'
    if short_rom.startswith(('mj4', 'axa')):
        return 'Mahjong'
    return 'Digital'

def _lindbergh_mapping_for_device(short_rom: str, device_type: str, is_real_wheel: bool) -> dict[str, str]:
    if device_type == 'gun':
        return dict(LINDBERGH_GUN_MAPPING)

    if device_type == 'wheel':
        mapping = dict(LINDBERGH_WHEEL_MAPPING)
        if not is_real_wheel:
            x = mapping.pop('x', None)
            y = mapping.pop('y', None)
            pageup = mapping.pop('pageup', None)
            pagedown = mapping.pop('pagedown', None)
            if x is not None:
                mapping['pageup'] = x
            if y is not None:
                mapping['b'] = y
            if pagedown is not None:
                mapping['x'] = pagedown
            if pageup is not None:
                mapping['y'] = pageup

        if short_rom in ('hdkotr',) or 'harley' in short_rom:
            mapping['x'] = 'BUTTON_2'
            mapping['l2'] = 'ANALOGUE_4'
            mapping['r2'] = 'ANALOGUE_1'
            mapping['joystick1left'] = 'ANALOGUE_2'
            mapping.pop('a', None)
            mapping.pop('y', None)
            mapping['pageup'] = 'BUTTON_4'
            mapping['pagedown'] = 'BUTTON_3'
        if short_rom == 'rtuned':
            mapping['x'] = 'BUTTON_DOWN'
            mapping['a'] = 'BUTTON_RIGHT'
            mapping['y'] = 'BUTTON_1_ON_PLAYER_2'
            mapping.pop('right', None)
        if short_rom.startswith('initiad'):
            mapping['x'] = 'BUTTON_1'
            mapping['up'] = 'BUTTON_UP'
            mapping['down'] = 'BUTTON_DOWN'
            mapping.pop('b', None)
        if short_rom.startswith('hummer'):
            mapping['a'] = 'BUTTON_DOWN_ON_PLAYER_2'
            mapping['x'] = 'BUTTON_DOWN'
            mapping.pop('pageup', None)
        if short_rom.startswith('segartv'):
            mapping['a'] = 'BUTTON_1_ON_PLAYER_2'
            mapping['x'] = 'BUTTON_DOWN'
            mapping.pop('pageup', None)
        if short_rom.startswith('outr'):
            mapping['x'] = 'BUTTON_DOWN'
        if short_rom in ('rtuned',) or short_rom.startswith(('segartv', 'outr', 'initiad')):
            mapping['pageup'] = 'BUTTON_DOWN_ON_PLAYER_2'
            mapping['pagedown'] = 'BUTTON_UP_ON_PLAYER_2'
        return mapping

    mapping = dict(LINDBERGH_PAD_MAPPING)
    if short_rom.startswith('outr'):
        mapping['x'] = 'BUTTON_DOWN'
        mapping['pageup'] = 'BUTTON_DOWN_ON_PLAYER_2'
        mapping['pagedown'] = 'BUTTON_UP_ON_PLAYER_2'
        mapping.pop('joystick1up', None)
        mapping.pop('down', None)
    if short_rom.startswith('hummer'):
        mapping['a'] = 'BUTTON_DOWN_ON_PLAYER_2'
        mapping['pageup'] = 'BUTTON_5'
        mapping['pagedown'] = 'BUTTON_6'
        mapping.pop('joystick1up', None)
        mapping.pop('down', None)
    if short_rom.startswith('initiad'):
        mapping['x'] = 'BUTTON_1'
        mapping.pop('joystick1up', None)
        mapping.pop('b', None)
    if short_rom == 'rtuned':
        mapping['a'] = 'BUTTON_RIGHT'
        mapping['y'] = 'BUTTON_1_ON_PLAYER_2'
        mapping.pop('joystick1up', None)
        mapping.pop('right', None)
        mapping.pop('down', None)
    if short_rom.startswith('segartv'):
        mapping['a'] = 'BUTTON_1_ON_PLAYER_2'
        mapping.pop('joystick1up', None)
        mapping.pop('down', None)
    if short_rom in ('hdkotr',) or 'harley' in short_rom:
        mapping['joystick1left'] = 'ANALOGUE_2'
        mapping['r2'] = 'ANALOGUE_1'
        mapping['l2'] = 'ANALOGUE_4'
        mapping['x'] = 'BUTTON_2'
        mapping['pageup'] = 'BUTTON_4'
        mapping['pagedown'] = 'BUTTON_3'
        mapping.pop('joystick1up', None)
        mapping.pop('a', None)
        mapping.pop('y', None)
    if short_rom.startswith('abcli'):
        mapping['a'] = 'BUTTON_1'
        mapping['b'] = 'BUTTON_2'
        mapping['x'] = 'BUTTON_3'
        mapping['r2'] = 'ANALOGUE_3'
        mapping.pop('l2', None)
        mapping.pop('y', None)
    return mapping

def _lindbergh_binding_to_value(binding: ESBinding, ctrl: ESControllerProfile, logical_name: str) -> Optional[str]:
    prefix = ctrl.device_path
    if not prefix:
        return None
    if binding.type in ('button', 'key'):
        return f'{prefix}:KEY:{binding.code}'
    if binding.type == 'axis':
        axis = 'ABS_NEG' if binding.value < 0 else 'ABS'
        return f'{prefix}:{axis}:{binding.code}'
    if binding.type == 'hat':
        axis_base = 16 + int(binding.code) * 2
        if binding.value in (1, 4):
            axis_base += 1
        return f'{prefix}:ABS:{axis_base}'
    return None

def _lindbergh_write_templates() -> tuple[configparser.ConfigParser, configparser.ConfigParser]:
    ini = _new_ini_parser()
    ini.optionxform = str
    ini.read(LINDBERGH_TEMPLATE_INI)
    controls = _new_ini_parser()
    controls.optionxform = str
    controls.read(LINDBERGH_TEMPLATE_CONTROLS)
    return ini, controls

register(Emulator('linuxloader', launch_linuxloader))
register(Emulator('steam', launch_steam, binaries=('steam',)))
register(Emulator('wine', launch_wine, binaries=('wine-tkg', 'wine'), hud_wrapper=True))
