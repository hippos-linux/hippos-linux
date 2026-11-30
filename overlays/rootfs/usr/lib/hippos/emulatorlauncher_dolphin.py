from __future__ import annotations

from typing import Optional
from pathlib import Path

from emulatorlauncher_shared import (
    NetplaySession,
    _game_bool,
    _game_value,
    ControllerInfo,
    ESBinding,
    ESControllerProfile,
    ESProfiles,
    LaunchContext,
    _build_game_env,
    _conf_bool,
    _conf_value,
    _ensure_section,
    _load_effective_hippos_conf,
    _load_es_input_configs,
    _load_hippos_conf,
    _log,
    _new_ini_parser,
    _pick_es_profile,
    _run_game_command,
    _require_emulator_bin,
)

from hippos_es_input import ABS_HAT0X, ABS_HAT3Y, ABS_MISC
from HipposPaths import CONFIGS, SAVES
from emulatorlauncher_registry import Emulator, register

def _write_dolphin_config(ctx: LaunchContext) -> None:
    conf = _load_effective_hippos_conf()
    profiles = _load_es_input_configs()
    DOLPHIN_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    parser = _new_ini_parser()
    if DOLPHIN_INI.exists():
        parser.read(DOLPHIN_INI)

    _ensure_section(parser, 'General')
    _ensure_section(parser, 'Core')
    _ensure_section(parser, 'DSP')
    _ensure_section(parser, 'Interface')
    _ensure_section(parser, 'Analytics')
    _ensure_section(parser, 'Display')
    _ensure_section(parser, 'GBA')

    qt_parser = _new_ini_parser()
    if DOLPHIN_QT_INI.exists():
        qt_parser.read(DOLPHIN_QT_INI)
    _ensure_section(qt_parser, 'Emulation')
    qt_parser.set('Emulation', 'StateSlot', _conf_value(conf, 'state_slot', '1'))
    with DOLPHIN_QT_INI.open('w', encoding='utf-8') as fh:
        qt_parser.write(fh)

    parser.set('General', 'ISOPath0', '/userdata/roms/wii')
    parser.set('General', 'ISOPath1', '/userdata/roms/gamecube')
    parser.set('General', 'ISOPaths', '2')
    parser.set('General', 'AutoIncrementSlot', str(_conf_bool(conf, 'incrementalsavestates', True)))
    parser.set('Analytics', 'PermissionAsked', 'True')
    parser.set('Interface', 'UsePanicHandlers', 'False')
    parser.set('Interface', 'OnScreenDisplayMessages', 'True' if _game_bool(conf, ctx, 'ShowDpMsg', False) or _conf_bool(conf, 'global.retroachievements', False) else 'False')
    parser.set('Interface', 'ConfirmStop', 'False')
    parser.set('Interface', 'SkipNKitWarning', 'True')
    parser.remove_option('Display', 'RenderToMain')
    parser.set('Display', 'Fullscreen', 'True')

    parser.set('Core', 'EnableCheats', str(_conf_bool(conf, 'dolphin_cheats_enabled', _conf_bool(conf, 'global.enable_cheats', False))))
    parser.set('Core', 'FastDiscSpeed', str(_game_bool(conf, ctx, 'enable_fastdisc', False)))
    parser.set('Core', 'CPUThread', str(_game_bool(conf, ctx, 'dual_core', True)))
    parser.set('Core', 'SyncGPU', str(_game_bool(conf, ctx, 'gpu_sync', False)))
    parser.set('Core', 'SelectedLanguage', _game_value(conf, ctx, 'gamecube_language', '0'))
    parser.set('Core', 'MMU', str(_game_bool(conf, ctx, 'enable_mmu', False)))
    parser.set('Core', 'WiimoteContinuousScanning', 'True')
    parser.set('Core', 'AutoDiscChange', 'True')
    parser.set('Core', 'SkipIPL', 'True' if _game_bool(conf, ctx, 'dolphin_SkipIPL', True) else 'False')

    gfx_backend = _conf_value(conf, 'gfxbackend', 'OGL').lower()
    parser.set('Core', 'GFXBackend', 'Vulkan' if gfx_backend == 'vulkan' else 'OGL')
    parser.set('Core', 'DPL2Decoder', 'True' if _game_bool(conf, ctx, 'dplii', False) else 'False')
    parser.set('Core', 'DSPHLE', 'False' if _game_bool(conf, ctx, 'dplii', False) else 'True')
    parser.set('DSP', 'Backend', 'Cubeb')
    parser.set('DSP', 'EnableJIT', 'True' if _game_bool(conf, ctx, 'dplii', False) else 'False')

    if ctx.system == 'gamecube':
        parser.set('Core', 'SIDevice0', '8' if ctx.wheel else '6')
        parser.set('Core', 'SIDevice1', '6')
    elif ctx.system == 'triforce':
        parser.set('Core', 'SIDevice0', '8' if ctx.wheel else '6')
        parser.set('Core', 'SIDevice1', '8' if ctx.wheel else '6')
    else:
        for idx in range(4):
            parser.set('Core', f'SIDevice{idx}', '6')

    if ctx.wheel and ctx.system in ('gamecube', 'triforce'):
        parser.set('Core', 'SIDevice0', '8')
        if ctx.system == 'triforce':
            parser.set('Core', 'SIDevice1', '8')

    gfx_parser = _new_ini_parser()
    if DOLPHIN_GFX_INI.exists():
        gfx_parser.read(DOLPHIN_GFX_INI)
    _ensure_section(gfx_parser, 'Settings')
    _ensure_section(gfx_parser, 'Hardware')
    gfx_parser.set('Settings', 'AspectRatio', _game_value(conf, ctx, 'dolphin_aspect_ratio', '0'))
    gfx_parser.set('Settings', 'ShowFPS', 'True' if _conf_bool(conf, 'show_fps', False) else 'False')
    hires_textures = 'True' if _game_bool(conf, ctx, 'hires_textures', False) else 'False'
    gfx_parser.set('Settings', 'HiresTextures', hires_textures)
    gfx_parser.set('Settings', 'CacheHiresTextures', hires_textures)
    gfx_parser.set('Settings', 'wideScreenHack', 'True' if _game_bool(conf, ctx, 'widescreen_hack', False) else 'False')

    with DOLPHIN_INI.open('w', encoding='utf-8') as fh:
        parser.write(fh)
    with DOLPHIN_GFX_INI.open('w', encoding='utf-8') as fh:
        gfx_parser.write(fh)

    _write_dolphin_controller_configs(ctx, profiles)
    if ctx.system == 'wii':
        _write_dolphin_wii_controller_configs(ctx, profiles, conf)

def dolphin_netplay_join_args(netplay: NetplaySession) -> list[str]:
    if netplay.session:
        target = ['-C', 'Dolphin.NetPlay.TraversalChoice=traversal', '-C', f'Dolphin.NetPlay.HostCode={netplay.session}']
    else:
        target = ['-C', 'Dolphin.NetPlay.TraversalChoice=direct', '-C', f'Dolphin.NetPlay.Address={netplay.host}']
    return [
        *target,
        '-C', f'Dolphin.NetPlay.ConnectPort={netplay.port}',
        '-C', f'Dolphin.NetPlay.Nickname={netplay.nickname}',
        '--netplay_join',
    ]

def dolphin_netplay_host_args(netplay: NetplaySession, rom: Path) -> list[str]:
    return [
        '-C', 'Dolphin.NetPlay.TraversalChoice=direct',
        '-C', f'Dolphin.NetPlay.HostPort={netplay.port}',
        '-C', 'Dolphin.NetPlay.UseUPNP=False',
        '-C', f'Dolphin.NetPlay.Nickname={netplay.nickname}',
        '--netplay_host', str(rom),
    ]

def launch_dolphin(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('dolphin-emu', 'dolphin')
    (SAVES / ctx.system).mkdir(parents=True, exist_ok=True)
    _write_dolphin_config(ctx)
    conf = _load_hippos_conf()
    if ctx.netplay.mode in ('client', 'spectator'):
        cmd = [str(bin_path), *dolphin_netplay_join_args(ctx.netplay)]
    elif ctx.netplay.mode == 'host':
        cmd = [str(bin_path), *dolphin_netplay_host_args(ctx.netplay, ctx.rom)]
    else:
        cmd = [str(bin_path), '-b', '-e', str(ctx.rom)]
    env = _build_game_env(conf, ctx)
    env['XDG_DATA_HOME'] = str(SAVES)
    result = _run_game_command(ctx, cmd, env)
    return result.returncode

DOLPHIN_CONFIG_DIR = CONFIGS / 'dolphin-emu'
DOLPHIN_INI        = DOLPHIN_CONFIG_DIR / 'Dolphin.ini'
DOLPHIN_GFX_INI    = DOLPHIN_CONFIG_DIR / 'GFX.ini'
DOLPHIN_QT_INI     = DOLPHIN_CONFIG_DIR / 'Qt.ini'

DOLPHIN_GC_MAPPING: dict[str, str] = {
    'a': 'Buttons/A',
    'b': 'Buttons/B',
    'x': 'Buttons/X',
    'y': 'Buttons/Y',
    'start': 'Buttons/Start',
    'select': 'Buttons/Z',
    'pageup': '',
    'pagedown': '',
    'up': 'D-Pad/Up',
    'down': 'D-Pad/Down',
    'left': 'D-Pad/Left',
    'right': 'D-Pad/Right',
    'l2': 'Triggers/L',
    'r2': 'Triggers/R',
    'joystick1up': 'Main Stick/Up',
    'joystick1left': 'Main Stick/Left',
    'joystick2up': 'C-Stick/Up',
    'joystick2left': 'C-Stick/Left',
    'hotkey': 'Buttons/Hotkey',
}

DOLPHIN_WII_MAPPING: dict[str, str] = {
    'a':             'Buttons/A',
    'b':             'Buttons/B',
    'x':             'Buttons/1',
    'y':             'Buttons/2',
    'start':         'Buttons/+',
    'select':        'Buttons/-',
    'pageup':        'Buttons/Home',
    'pagedown':      '',
    'up':            'D-Pad/Up',
    'down':          'D-Pad/Down',
    'left':          'D-Pad/Left',
    'right':         'D-Pad/Right',
    'l2':            'Nunchuk/Buttons/C',
    'r2':            'Nunchuk/Buttons/Z',
    'joystick1up':   'Nunchuk/Stick/Up',
    'joystick1left': 'Nunchuk/Stick/Left',
    'joystick2up':   'IR/Up',
    'joystick2left': 'IR/Left',
    'hotkey':        'Buttons/Hotkey',
}

DOLPHIN_WII_SIDEWAYS_BUTTONS: dict[str, str] = {
    'x': 'Buttons/B',
    'y': 'Buttons/A',
    'a': 'Buttons/2',
    'b': 'Buttons/1',
    'l2': 'Shake/Z',
    'r2': '',
}

DOLPHIN_WII_CLASSIC_MAPPING: dict[str, str] = {
    'a': 'Classic/Buttons/A',
    'b': 'Classic/Buttons/B',
    'x': 'Classic/Buttons/X',
    'y': 'Classic/Buttons/Y',
    'start': 'Classic/Buttons/+',
    'select': 'Classic/Buttons/-',
    'up': 'Classic/D-Pad/Up',
    'down': 'Classic/D-Pad/Down',
    'left': 'Classic/D-Pad/Left',
    'right': 'Classic/D-Pad/Right',
    'joystick1up': 'Classic/Left Stick/Up',
    'joystick1left': 'Classic/Left Stick/Left',
    'joystick2up': 'Classic/Right Stick/Up',
    'joystick2left': 'Classic/Right Stick/Left',
}

DOLPHIN_WII_CLASSIC_SHOULDERS: dict[str, dict[str, str]] = {
    'cc':  {'pageup': 'Classic/Buttons/ZL', 'pagedown': 'Classic/Buttons/ZR',
            'l2': 'Classic/Triggers/L', 'r2': 'Classic/Triggers/R'},
    'pro': {'pageup': 'Classic/Triggers/L', 'pagedown': 'Classic/Triggers/R',
            'l2': 'Classic/Buttons/ZL', 'r2': 'Classic/Buttons/ZR'},
}

DOLPHIN_WII_SIDEWAYS_STICK2: dict[str, tuple[str, str]] = {
    'side': ('Tilt/Forward', 'Tilt/Left'),
    'it': ('Tilt/Forward', 'Tilt/Left'),
    'is': ('Swing/Up', 'Swing/Left'),
    'in': ('Nunchuk/Stick/Up', 'Nunchuk/Stick/Left'),
}

DOLPHIN_STICK_OPPOSITES: dict[str, str] = {
    'Main Stick/Up': 'Main Stick/Down',
    'Main Stick/Left': 'Main Stick/Right',
    'C-Stick/Up': 'C-Stick/Down',
    'C-Stick/Left': 'C-Stick/Right',
    'Nunchuk/Stick/Up': 'Nunchuk/Stick/Down',
    'Nunchuk/Stick/Left': 'Nunchuk/Stick/Right',
    'IR/Up': 'IR/Down',
    'IR/Left': 'IR/Right',
    'Swing/Up': 'Swing/Down',
    'Swing/Left': 'Swing/Right',
    'Tilt/Forward': 'Tilt/Backward',
    'Tilt/Left': 'Tilt/Right',
    'Classic/Left Stick/Up': 'Classic/Left Stick/Down',
    'Classic/Left Stick/Left': 'Classic/Left Stick/Right',
    'Classic/Right Stick/Up': 'Classic/Right Stick/Down',
    'Classic/Right Stick/Left': 'Classic/Right Stick/Right',
}

DOLPHIN_STICK_INPUTS = ('joystick1up', 'joystick1left', 'joystick2up', 'joystick2left')

DOLPHIN_MOUSE_POINTER = 'XInput2/0/Virtual core pointer'
DOLPHIN_WII_MOUSE_BUTTONS = {'Buttons/A': 'Click 1', 'Buttons/B': 'Click 3'}

DOLPHIN_WHEEL_MAPPING: dict[str, str] = {
    'select': 'Buttons/Z',
    'start': 'Buttons/Start',
    'up': 'D-Pad/Up',
    'down': 'D-Pad/Down',
    'left': 'D-Pad/Left',
    'right': 'D-Pad/Right',
    'a': 'Buttons/A',
    'b': 'Buttons/B',
    'x': 'Buttons/X',
    'y': 'Buttons/Y',
    'pageup': 'Triggers/L-Analog',
    'pagedown': 'Triggers/R-Analog',
    'r2': 'Main Stick/Up',
    'l2': 'Main Stick/Down',
    'joystick1left': 'Main Stick/Left',
}

def _write_dolphin_controller_configs(ctx: LaunchContext, profiles: ESProfiles) -> None:
    if ctx.system not in ('gamecube', 'triforce'):
        return

    config_path = DOLPHIN_CONFIG_DIR / 'GCPadNew.ini'
    config_path.parent.mkdir(parents=True, exist_ok=True)
    profile_counts: dict[str, int] = {}
    with config_path.open('w', encoding='utf-8') as fh:
        for ctrl in ctx.controllers:
            profile = _pick_es_profile(profiles, ctrl)
            device_name = ctrl.evdev_name
            nsamepad = profile_counts.get(device_name, 0)
            profile_counts[device_name] = nsamepad + 1
            if profile is None:
                _log.warning("No ES input profile matched controller %s (%s)", ctrl.name, ctrl.guid)
                continue

            mapping = DOLPHIN_WHEEL_MAPPING if ctrl.is_wheel and ctx.system in ('gamecube', 'triforce') else DOLPHIN_GC_MAPPING
            section = f'GCPad{ctrl.player}'
            fh.write(f'[{section}]\n')
            fh.write(f'Device = evdev/{nsamepad}/{device_name}\n')
            if ctrl.is_wheel and ctx.system in ('gamecube', 'triforce'):
                fh.write('Rumble/Motor = Constant\n')
                fh.write('Rumble/Motor/Range = -100.\n')
                fh.write('Main Stick/Dead Zone = 0.\n')

            _write_dolphin_bindings(fh, mapping, ctrl, profile)
            fh.write('\n')

def _write_dolphin_bindings(fh, mapping: dict[str, str], ctrl: ControllerInfo, profile: ESControllerProfile,
                            extra_inputs: dict[str, str] | None = None) -> None:
    alternatives = dict(extra_inputs or {})
    for logical_name, target in mapping.items():
        if not target:
            continue
        binding = profile.inputs.get(logical_name)
        if binding is None:
            continue
        value = _es_binding_to_dolphin(binding, target, ctrl, profile)
        if value is None:
            continue
        if target in alternatives:
            value = f'{value} | {alternatives.pop(target)}'
        fh.write(f'{target} = {value}\n')
        opposite = DOLPHIN_STICK_OPPOSITES.get(target)
        if opposite and logical_name in DOLPHIN_STICK_INPUTS and binding.type == 'axis':
            fh.write(f'{opposite} = {_dolphin_flip_axis(value)}\n')
    for target, value in alternatives.items():
        fh.write(f'{target} = {value}\n')

def _dolphin_flip_axis(value: str) -> str:
    return value[:-2] + ('+' if value[-2] == '-' else '-') + value[-1]

def _dolphin_wii_layout(conf: dict[str, str], ctx: LaunchContext) -> tuple[dict[str, str], dict[str, str]]:
    mode = _game_value(conf, ctx, 'controller_mode', 'disabled')
    mapping = dict(DOLPHIN_WII_MAPPING)
    options = {'Extension': 'Nunchuk'}
    if mode in DOLPHIN_WII_CLASSIC_SHOULDERS:
        mapping.update(DOLPHIN_WII_CLASSIC_MAPPING)
        mapping.update(DOLPHIN_WII_CLASSIC_SHOULDERS[mode])
        options['Extension'] = 'Classic'
    elif mode in DOLPHIN_WII_SIDEWAYS_STICK2:
        mapping.update(DOLPHIN_WII_SIDEWAYS_BUTTONS)
        mapping['joystick1up'], mapping['joystick1left'] = 'IR/Up', 'IR/Left'
        mapping['joystick2up'], mapping['joystick2left'] = DOLPHIN_WII_SIDEWAYS_STICK2[mode]
        options['Options/Sideways Wiimote'] = 'True'
        if mode == 'in':
            mapping['l2'], mapping['r2'] = 'Nunchuk/Buttons/C', 'Nunchuk/Buttons/Z'
        else:
            options['Extension'] = 'None'
    if _game_bool(conf, ctx, 'mouseir', False):
        for logical_name, target in mapping.items():
            if target.startswith('IR/'):
                mapping[logical_name] = ''
    return mapping, options

def _write_dolphin_wii_pointer_and_motion(fh, conf: dict[str, str], ctx: LaunchContext, ctrl: ControllerInfo, nsamepad: int) -> None:
    if _game_bool(conf, ctx, 'mouseir', False):
        for direction, cursor in (('Up', 'Y-'), ('Down', 'Y+'), ('Left', 'X-'), ('Right', 'X+')):
            fh.write(f'IR/{direction} = `{DOLPHIN_MOUSE_POINTER}:Cursor {cursor}`\n')
    if _game_bool(conf, ctx, 'dsmotion', False):
        sensors = f'evdev/{nsamepad}/{ctrl.evdev_name} Motion Sensors'
        for target, source in (('IMUGyroscope/Pitch Up', 'Gyro X-'), ('IMUGyroscope/Pitch Down', 'Gyro X+'),
                               ('IMUGyroscope/Roll Left', 'Gyro Z-'), ('IMUGyroscope/Roll Right', 'Gyro Z+'),
                               ('IMUGyroscope/Yaw Left', 'Gyro Y-'), ('IMUGyroscope/Yaw Right', 'Gyro Y+'),
                               ('IMUAccelerometer/Left', 'Accel X-'), ('IMUAccelerometer/Right', 'Accel X+'),
                               ('IMUAccelerometer/Forward', 'Accel Z-'), ('IMUAccelerometer/Backward', 'Accel Z+'),
                               ('IMUAccelerometer/Up', 'Accel Y-'), ('IMUAccelerometer/Down', 'Accel Y+')):
            fh.write(f'{target} = `{sensors}:{source}`\n')

def _write_dolphin_wii_controller_configs(ctx: LaunchContext, profiles: ESProfiles, conf: dict[str, str]) -> None:
    mapping, options = _dolphin_wii_layout(conf, ctx)
    emulated = _game_value(conf, ctx, 'emulatedwiimotes', '1').lower() not in ('0', 'false', 'off')
    config_path = DOLPHIN_CONFIG_DIR / 'WiimoteNew.ini'
    config_path.parent.mkdir(parents=True, exist_ok=True)
    profile_counts: dict[str, int] = {}
    with config_path.open('w', encoding='utf-8') as fh:
        if not emulated:
            for slot in range(1, 5):
                fh.write(f'[Wiimote{slot}]\nSource = 2\n\n')
            return
        written: set[int] = set()
        for ctrl in ctx.controllers:
            profile = _pick_es_profile(profiles, ctrl)
            device_name = ctrl.evdev_name
            nsamepad = profile_counts.get(device_name, 0)
            profile_counts[device_name] = nsamepad + 1
            if profile is None:
                _log.warning("No ES input profile matched controller %s (%s)", ctrl.name, ctrl.guid)
                continue

            written.add(ctrl.player)
            fh.write(f'[Wiimote{ctrl.player}]\n')
            fh.write(f'Device = evdev/{nsamepad}/{device_name}\n')
            fh.write('Source = 1\n')
            for key, value in options.items():
                fh.write(f'{key} = {value}\n')
            mouse_buttons = ({target: f'`{DOLPHIN_MOUSE_POINTER}:{button}`'
                              for target, button in DOLPHIN_WII_MOUSE_BUTTONS.items()}
                             if _game_bool(conf, ctx, 'mouseir', False) else None)
            _write_dolphin_bindings(fh, mapping, ctrl, profile, extra_inputs=mouse_buttons)
            _write_dolphin_wii_pointer_and_motion(fh, conf, ctx, ctrl, nsamepad)
            fh.write('\n')

        for slot in range(1, 5):
            if slot not in written:
                fh.write(f'[Wiimote{slot}]\n')
                fh.write('Source = 0\n\n')

def _dolphin_axis_numbers(abs_codes: tuple[int, ...]) -> dict[int, int]:
    return {code: number for number, code in enumerate(code for code in abs_codes if code < ABS_MISC)}

def _dolphin_axis(ctrl: ControllerInfo, sdl_axis: int) -> Optional[int]:
    abs_codes = ctrl.evdev_abs_codes
    sdl_axis_codes = [code for code in abs_codes if not ABS_HAT0X <= code <= ABS_HAT3Y]
    if sdl_axis >= len(sdl_axis_codes):
        return sdl_axis
    return _dolphin_axis_numbers(abs_codes).get(sdl_axis_codes[sdl_axis])

def _dolphin_hat_axis(ctrl: ControllerInfo, hat: int, vertical: bool) -> Optional[int]:
    abs_codes = ctrl.evdev_abs_codes
    offset = 2 * hat + int(vertical)
    if not abs_codes:
        return ctrl.nb_axes + offset
    return _dolphin_axis_numbers(abs_codes).get(ABS_HAT0X + offset)

def _es_binding_to_dolphin(binding: ESBinding, target: str, ctrl: ControllerInfo, profile: ESControllerProfile) -> Optional[str]:
    if binding.type == 'button':
        return f'`Button {binding.code}`'

    if binding.type == 'hat':
        vertical = binding.value in (1, 4)
        axis = _dolphin_hat_axis(ctrl, binding.code, vertical)
        if axis is None:
            return None
        return f'`Axis {axis}{"-" if binding.value in (1, 8) else "+"}`'

    if binding.type == 'axis':
        prefix = 'Full ' if target in {'Triggers/L-Analog', 'Triggers/R-Analog'} else ''
        axis = _dolphin_axis(ctrl, binding.code)
        if axis is None:
            return None
        if binding.value < 0:
            return f'`{prefix}Axis {axis}-`'
        return f'`{prefix}Axis {axis}+`'

    if binding.type == 'key':
        return f'`Button {binding.code}`'

    return None

register(Emulator('dolphin', launch_dolphin, binaries=('dolphin-emu', 'dolphin'), packages=('dolphin-emu',)))
register(Emulator('dolphin-emu', launch_dolphin, binaries=('dolphin-emu', 'dolphin'), hotkeys='dolphin'))
