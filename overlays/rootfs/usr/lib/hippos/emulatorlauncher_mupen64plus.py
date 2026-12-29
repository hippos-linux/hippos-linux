from __future__ import annotations

import math
from pathlib import Path
from typing import TYPE_CHECKING, Mapping, Optional

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _conf_bool,
    _ensure_section,
    _game_bool,
    _game_int,
    _game_value,
    _load_es_input_configs,
    _load_hippos_conf,
    _new_ini_parser,
    _pick_es_profile,
    _require_emulator_bin,
    _run_game_command,
)

from HipposPaths import BIOS, CONFIGS, SAVES, SCREENSHOTS
from emulatorlauncher_registry import Emulator, register
from hippos_es_input import ControllerInfo, ESBinding, ESControllerProfile

if TYPE_CHECKING:
    import configparser

CONFIG_DIR = CONFIGS / 'mupen64plus'
CONFIG_FILE = CONFIG_DIR / 'mupen64plus.cfg'
SAVES_DIR = SAVES / 'n64'
DISK_SUFFIXES = ('.ndd', '.d64')
STATE_SLOTS = range(10)
KEYSYM_F8 = 289

AUDIO_BUFFERS = {
    'Very High': (16384, 4096, 2048),
    'High':      (16384, 2048, 1024),
    'Medium':    (8192, 2048, 1024),
    'Low':       (4096, 1024, 512),
}

GLIDEN64_ASPECT = {'4/3': 1, '16/9': 2}
GLIDE64MK2_ASPECT = {'4/3': 0, '16/9': 1}
GLIDE64MK2_FILTERING = {'1': 2, '2': 1, '3': 1}
TEXTURE_ENHANCEMENT = {'1': 2, '2': 3, '3': 4, '4': 6, '5': 8}

AXIS_PEAK = 32768
MIN_SENSITIVITY = 0.1
MAX_PLAYERS = 4
N64_PADS = frozenset({
    'N64 Controller',
    'Nintendo Co., Ltd. N64 Controller',
    '8BitDo N64 Modkit',
    '8BitDo 64 BT',
    '8BitDo 8BitDo 64 Bluetooth Controller',
})

COMMON_BUTTONS = {
    'start':    'Start',
    'pagedown': 'R Trig',
    'up':       'DPad U',
    'down':     'DPad D',
    'left':     'DPad L',
    'right':    'DPad R',
    'l3':       'Mempak switch',
    'r3':       'Rumblepak switch',
}
RETROPAD_BUTTONS = COMMON_BUTTONS | {
    'b':      'A Button',
    'y':      'B Button',
    'a':      'C Button R',
    'x':      'C Button U',
    'l2':     'Z Trig',
    'pageup': 'L Trig',
}
N64_PAD_BUTTONS = COMMON_BUTTONS | {
    'b':      'A Button',
    'a':      'B Button',
    'x':      'C Button U',
    'y':      'C Button L',
    'l2':     'C Button D',
    'r2':     'C Button R',
    'select': 'Z Trig',
    'pageup': 'L Trig',
}
C_STICK = {
    'joystick2up':   ('C Button U', 'C Button D'),
    'joystick2left': ('C Button L', 'C Button R'),
}
ANALOG_STICK = {
    'X Axis': ('joystick1left', 'left', 'right'),
    'Y Axis': ('joystick1up', 'up', 'down'),
}
N64_CONTROLS = (
    'DPad R', 'DPad L', 'DPad D', 'DPad U', 'Start', 'Z Trig', 'B Button', 'A Button',
    'C Button R', 'C Button L', 'C Button D', 'C Button U', 'R Trig', 'L Trig',
    'Mempak switch', 'Rumblepak switch', 'X Axis', 'Y Axis',
)
HAT_DIRECTIONS = {1: 'Up', 2: 'Right', 4: 'Down', 8: 'Left'}


def _quoted(value: object) -> str:
    return f'"{value}"'


def _update_section(parser: configparser.ConfigParser, section: str, values: Mapping[str, object]) -> None:
    _ensure_section(parser, section)
    for key, value in values.items():
        parser.set(section, key, str(value))


def _button_binding(binding: ESBinding, reverse: bool = False) -> str:
    if binding.type == 'button':
        return f'button({binding.code})'
    if binding.type == 'hat' and binding.value in HAT_DIRECTIONS:
        return f'hat({binding.code} {HAT_DIRECTIONS[binding.value]})'
    if binding.type == 'axis':
        return f"axis({binding.code}{'+' if (binding.value > 0) != reverse else '-'})"
    return ''


def _axis_binding(low: ESBinding, high: Optional[ESBinding]) -> str:
    if low.type == 'axis':
        return f'axis({low.code}-,{low.code}+)' if low.value < 0 else f'axis({low.code}+,{low.code}-)'
    if high is None or high.type != low.type:
        return ''
    if low.type == 'button':
        return f'button({low.code},{high.code})'
    if low.type == 'hat' and low.value in HAT_DIRECTIONS and high.value in HAT_DIRECTIONS:
        return f'hat({low.code} {HAT_DIRECTIONS[low.value]} {HAT_DIRECTIONS[high.value]})'
    return ''


def _n64_controls(profile: ESControllerProfile, n64_pad: bool) -> dict[str, str]:
    inputs = profile.inputs
    buttons = dict(N64_PAD_BUTTONS if n64_pad else RETROPAD_BUTTONS)
    if not n64_pad and 'l2' not in inputs:
        buttons['pageup'] = 'Z Trig'
    if 'joystick1left' not in inputs:
        for direction in ('up', 'down', 'left', 'right'):
            del buttons[direction]

    controls: dict[str, list[str]] = {name: [] for name in N64_CONTROLS}
    for es_name, control in buttons.items():
        if es_name in inputs:
            controls[control].append(_button_binding(inputs[es_name]))
    if not n64_pad:
        for es_name, (toward, away) in C_STICK.items():
            stick = inputs.get(es_name)
            if stick is not None and stick.type == 'axis':
                controls[toward].append(_button_binding(stick))
                controls[away].append(_button_binding(stick, reverse=True))
    for control, (stick, low, high) in ANALOG_STICK.items():
        if stick in inputs:
            controls[control].append(_axis_binding(inputs[stick], inputs.get(high)))
        elif low in inputs:
            controls[control].append(_axis_binding(inputs[low], inputs.get(high)))
    return {name: ' '.join(filter(None, bindings)) for name, bindings in controls.items()}


def _is_n64_pad(conf: dict[str, str], ctx: LaunchContext, controller: ControllerInfo) -> bool:
    choice = _game_value(conf, ctx, f'mupen64-controller{controller.player}')
    return choice == 'n64' if choice else controller.name in N64_PADS


def _game_float(conf: dict[str, str], ctx: LaunchContext, key: str, default: float) -> float:
    try:
        value = float(_game_value(conf, ctx, key, str(default)))
    except ValueError:
        return default
    return value if math.isfinite(value) else default


def _controller_section(conf: dict[str, str], ctx: LaunchContext, controller: ControllerInfo,
                        profile: ESControllerProfile) -> dict[str, object]:
    sensitivity = _game_float(conf, ctx, f'mupen64-sensitivity{controller.player}', 1.0)
    peak = round(AXIS_PEAK / max(sensitivity, MIN_SENSITIVITY))
    deadzone = 0 if controller.is_wheel else round(
        AXIS_PEAK * _game_float(conf, ctx, f'mupen64-deadzone{controller.player}', 0.01))
    return {
        'version': 2,
        'mode': 0,
        'device': controller.index,
        'name': _quoted(controller.name.replace('"', '')),
        'plugged': True,
        'mouse': False,
        'AnalogDeadzone': _quoted(f'{deadzone},{deadzone}'),
        'AnalogPeak': _quoted(f'{peak},{peak}'),
    } | {name: _quoted(binding) for name, binding in _n64_controls(profile, _is_n64_pad(conf, ctx, controller)).items()}


def _write_controllers(parser: configparser.ConfigParser, conf: dict[str, str], ctx: LaunchContext) -> None:
    profiles = _load_es_input_configs()
    sections: dict[int, dict[str, object]] = {}
    for controller in ctx.controllers:
        profile = _pick_es_profile(profiles, controller)
        if profile is not None and controller.player <= MAX_PLAYERS:
            sections[controller.player] = _controller_section(conf, ctx, controller, profile)

    unused = {'version': 2, 'mode': 0 if sections else 2, 'device': -1, 'name': _quoted(''), 'plugged': False}
    for player in range(1, MAX_PLAYERS + 1):
        section = f'Input-SDL-Control{player}'
        _update_section(parser, section, sections.get(player, unused))
        if not parser.has_option(section, 'plugin'):
            parser.set(section, 'plugin', '2')


def _state_slot(ctx: LaunchContext) -> int:
    slot = int(ctx.state_slot or 0)
    if slot in STATE_SLOTS:
        return slot

    def saved_at(candidate: int) -> float:
        state = SAVES_DIR / f'{ctx.rom.name}.st{candidate}'
        return state.stat().st_mtime if state.exists() else 0

    return min(STATE_SLOTS, key=saved_at)


def _core_settings(conf: dict[str, str], ctx: LaunchContext) -> dict[str, object]:
    return {
        'Version': '1.01',
        'ScreenshotPath': _quoted(SCREENSHOTS),
        'SaveStatePath': _quoted(SAVES_DIR),
        'SaveSRAMPath': _quoted(SAVES_DIR),
        'SharedDataPath': _quoted(''),
        'SaveFilename': _quoted(ctx.rom.name),
        'CurrentStateSlot': _state_slot(ctx),
        'AutoStateSlotIncrement': _conf_bool(conf, 'incrementalsavestates', True),
        'DisableExtraMem': _game_bool(conf, ctx, 'mupen64plus_DisableExtraMem'),
    }


def _audio_settings(conf: dict[str, str], ctx: LaunchContext) -> dict[str, object]:
    size, target, secondary = AUDIO_BUFFERS.get(_game_value(conf, ctx, 'mupen64plus_AudioBuffer'),
                                                AUDIO_BUFFERS['Medium'])
    return {
        'Version': 1,
        'AUDIO_SYNC': _game_bool(conf, ctx, 'mupen64plus_AudioSync'),
        'PRIMARY_BUFFER_SIZE': size,
        'PRIMARY_BUFFER_TARGET': target,
        'SECONDARY_BUFFER_SIZE': secondary,
    }


def _write_video(parser: configparser.ConfigParser, conf: dict[str, str], ctx: LaunchContext) -> None:
    resolution = ctx.resolution or (1920, 1080)
    ratio = _game_value(conf, ctx, 'mupen64plus_ratio') or _game_value(conf, ctx, 'ratio')
    anisotropy = _game_int(conf, ctx, 'mupen64plus_Anisotropic')
    antialiasing = _game_int(conf, ctx, 'mupen64plus_AntiAliasing')
    enhancement = _game_value(conf, ctx, 'mupen64plus_TextureEnhancement')
    custom_textures = _game_bool(conf, ctx, 'mupen64plus_LoadHiResTextures')
    frameskip = _game_value(conf, ctx, 'mupen64plus_frameskip', '0')

    _update_section(parser, 'Video-General', {
        'Fullscreen': True,
        'ScreenWidth': max(resolution),
        'ScreenHeight': min(resolution),
        'VerticalSync': True,
    })
    _update_section(parser, 'Video-GLideN64', {
        'AspectRatio': GLIDEN64_ASPECT.get(ratio, 1),
        'UseNativeResolutionFactor': _game_int(conf, ctx, 'internalresolution'),
        'anisotropy': anisotropy,
        'MultiSampling': antialiasing,
        'txEnhancementMode': TEXTURE_ENHANCEMENT.get(enhancement, 0),
        'txHiresEnable': custom_textures,
    })
    _update_section(parser, 'Video-Glide64mk2', {
        'aspect': GLIDE64MK2_ASPECT.get(ratio, -1),
        'adjust_aspect': GLIDE64MK2_ASPECT.get(ratio, -1),
        'filtering': GLIDE64MK2_FILTERING.get(_game_value(conf, ctx, 'mupen64plus_Mipmapping'), -1),
        'wrpAnisotropic': anisotropy > 0,
        'wrpAntiAliasing': antialiasing,
        'ghq_enht': TEXTURE_ENHANCEMENT.get(enhancement, 0),
        'ghq_hirs': int(custom_textures),
        'autoframeskip': frameskip == 'automatic',
        'maxframeskip': 5 if frameskip == 'automatic' else frameskip,
        'fb_read_always': _game_int(conf, ctx, 'mupen64plus_fb_read_always', -1),
    })


def _disk_settings(ctx: LaunchContext) -> dict[str, object]:
    if ctx.system != 'n64dd':
        return {'IPL-ROM': _quoted(''), 'Disk': _quoted('')}
    disk = ctx.rom if ctx.rom.suffix.lower() in DISK_SUFFIXES else ctx.rom.with_suffix('.ndd')
    return {'IPL-ROM': _quoted(BIOS / '64DD_IPL.bin'), 'Disk': _quoted(disk if disk.exists() else '')}


def write_mupen64plus_config(conf: dict[str, str], ctx: LaunchContext) -> None:
    parser = _new_ini_parser()
    if CONFIG_FILE.exists():
        parser.read(CONFIG_FILE, encoding='utf-8')
    _update_section(parser, 'Core', _core_settings(conf, ctx))
    _update_section(parser, 'CoreEvents', {'Version': 1, 'Kbd Mapping Increment Slot': KEYSYM_F8})
    _update_section(parser, 'Audio-SDL', _audio_settings(conf, ctx))
    _write_video(parser, conf, ctx)
    _update_section(parser, '64DD', _disk_settings(ctx))
    _write_controllers(parser, conf, ctx)
    with CONFIG_FILE.open('w', encoding='utf-8') as config:
        parser.write(config)


def _video_plugin(conf: dict[str, str], ctx: LaunchContext, plugin_dir: Path) -> Path:
    plugin = plugin_dir / f"mupen64plus-video-{_game_value(conf, ctx, 'mupen64plus_video', 'gliden64')}.so"
    return plugin if plugin.exists() else plugin_dir / 'mupen64plus-video-glide64mk2.so'


def launch_mupen64plus(ctx: LaunchContext) -> int:
    conf = _load_hippos_conf()
    bin_path = _require_emulator_bin('mupen64plus')
    package = bin_path.parent.parent
    plugin_dir = package / 'lib' / 'mupen64plus'

    SAVES_DIR.mkdir(parents=True, exist_ok=True)
    (CONFIG_DIR / 'hires_texture').mkdir(parents=True, exist_ok=True)
    write_mupen64plus_config(conf, ctx)

    cmd = [
        str(bin_path),
        '--corelib', str(package / 'lib' / 'libmupen64plus.so.2'),
        '--plugindir', str(plugin_dir),
        '--gfx', str(_video_plugin(conf, ctx, plugin_dir)),
        '--configdir', str(CONFIG_DIR),
        '--datadir', str(package / 'share' / 'mupen64plus'),
    ]
    if ctx.state_filename:
        cmd += ['--savestate', ctx.state_filename]
    if cheats := _game_value(conf, ctx, 'mupen64plus_cheats'):
        cmd += ['--cheats', cheats]
    cmd.append(str(ctx.rom))

    env = _build_game_env(conf, ctx)
    env['XDG_DATA_HOME'] = str(CONFIGS)
    return _run_game_command(ctx, cmd, env).returncode


register(Emulator('mupen64plus', launch_mupen64plus))
