from __future__ import annotations

import configparser

from emulatorlauncher_shared import (
    NetplaySession,
    _game_value,
    LaunchContext,
    _build_game_env,
    _conf_bool,
    _conf_value,
    _display_resolution_from_conf,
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

from HipposPaths import CONFIGS, SAVES
from emulatorlauncher_registry import Emulator, register

def _lightgun_color(index: int) -> str:
    palette = (
        '-1073741571',
        '-1057153792',
        '-1073479933',
        '-1056964609',
    )
    return palette[(index - 1) % len(palette)]

_FLYCAST_MAPPING_DIR = CONFIGS / 'flycast' / 'mappings'

_FLYCAST_HAT_CODES = {1: 256, 2: 259, 4: 257, 8: 258}

_FLYCAST_DREAMCAST_MAP = {
    'up':            {'button': 'btn_dpad1_up',       'hat': 'btn_dpad1_up',       'axis': 'btn_dpad1_up'},
    'down':          {'button': 'btn_dpad1_down',     'hat': 'btn_dpad1_down'},
    'left':          {'button': 'btn_dpad1_left',     'hat': 'btn_dpad1_left',     'axis': 'btn_dpad1_left'},
    'right':         {'button': 'btn_dpad1_right',    'hat': 'btn_dpad1_right'},
    'joystick1left': {'axis': 'btn_analog_left'},
    'joystick1up':   {'axis': 'btn_analog_up'},
    'joystick2left': {'axis': 'axis2_left'},
    'joystick2up':   {'axis': 'axis2_up'},
    'b':             {'button': 'btn_a'},
    'a':             {'button': 'btn_b'},
    'y':             {'button': 'btn_x'},
    'x':             {'button': 'btn_y'},
    'l2':            {'axis': 'axis_trigger_left',    'button': 'btn_trigger_left'},
    'r2':            {'axis': 'axis_trigger_right',   'button': 'btn_trigger_right'},
    'start':         {'button': 'btn_start'},
}

_FLYCAST_ARCADE_MAP = {
    **_FLYCAST_DREAMCAST_MAP,
    'y':       {'button': 'btn_c'},
    'x':       {'button': 'btn_x'},
    'pageup':  {'button': 'btn_y'},
    'pagedown':{'button': 'btn_z'},
    'l3':      {'button': 'btn_dpad2_up'},
    'r3':      {'button': 'btn_dpad2_down'},
    'select':  {'button': 'btn_d'},
}

_FLYCAST_AXIS_OPPOSITE = {
    'joystick1left': 'btn_analog_right',
    'joystick1up':   'btn_analog_down',
    'joystick2left': 'axis2_right',
    'joystick2up':   'axis2_down',
    'up':            'btn_dpad1_down',
    'left':          'btn_dpad1_right',
}

def _write_flycast_controller_mapping(ctx: LaunchContext) -> None:
    arcade_systems = {'naomi', 'naomi2', 'atomiswave', 'hikaru'}
    mapping = _FLYCAST_ARCADE_MAP if ctx.system in arcade_systems else _FLYCAST_DREAMCAST_MAP
    suffix = '_arcade' if ctx.system in arcade_systems else ''

    profiles = _load_es_input_configs()
    _FLYCAST_MAPPING_DIR.mkdir(parents=True, exist_ok=True)

    for ctrl in ctx.controllers:
        profile = _pick_es_profile(profiles, ctrl)
        if profile is None:
            continue

        cfg = configparser.ConfigParser(interpolation=None)
        for section in ('analog', 'digital', 'emulator'):
            cfg.add_section(section)

        analog_bind = 0
        digital_bind = 0

        for es_name, type_map in mapping.items():
            binding = profile.inputs.get(es_name)
            if binding is None:
                continue
            btype = binding.type
            if btype not in type_map:
                continue
            action = type_map[btype]

            if btype == 'hat':
                code = _FLYCAST_HAT_CODES.get(abs(binding.value), 256)
                cfg.set('digital', f'bind{digital_bind}', f'{code}:{action}')
                digital_bind += 1

            elif btype == 'button':
                cfg.set('digital', f'bind{digital_bind}', f'{binding.code}:{action}')
                digital_bind += 1

            elif btype == 'axis':
                sign = '+' if es_name in ('l2', 'r2') else '-'
                code = f'{binding.code}{sign}'
                cfg.set('analog', f'bind{analog_bind}', f'{code}:{action}')
                analog_bind += 1
                opposite = _FLYCAST_AXIS_OPPOSITE.get(es_name)
                if opposite:
                    opp_sign = '+' if sign == '-' else '-'
                    cfg.set('analog', f'bind{analog_bind}', f'{binding.code}{opp_sign}:{opposite}')
                    analog_bind += 1

        cfg.set('emulator', 'dead_zone',     '10')
        cfg.set('emulator', 'mapping_name',  'Default')
        cfg.set('emulator', 'rumble_power',  '100')
        cfg.set('emulator', 'version',       '3')

        name = ctrl.name.replace('/', '_')
        cfg_path = _FLYCAST_MAPPING_DIR / f'SDL_{name}{suffix}.cfg'
        with cfg_path.open('w') as fh:
            cfg.write(fh)
        _log.info("Wrote Flycast controller mapping: %s", cfg_path)

def _write_flycast_config(ctx: LaunchContext) -> None:
    conf = _load_effective_hippos_conf()
    FLYCAST_CONFIG_DIR.mkdir(parents=True, exist_ok=True)

    parser = _new_ini_parser()
    if FLYCAST_EMU_CFG.exists():
        parser.read(FLYCAST_EMU_CFG, encoding='utf-8')

    for section in ('input', 'config', 'window', 'achievements'):
        _ensure_section(parser, section)

    parser.set('window', 'fullscreen', 'yes')
    display_resolution = _display_resolution_from_conf(conf)
    if display_resolution is not None:
        width, height = display_resolution
        parser.set('window', 'width', str(width))
        parser.set('window', 'height', str(height))
    parser.set('config', 'rend.Resolution', _game_value(conf, ctx, 'flycast_render_resolution', '480'))
    parser.set('config', 'rend.WideScreen', _game_value(conf, ctx, 'flycast_ratio', 'no'))
    parser.set('config', 'rend.Rotate90', _game_value(conf, ctx, 'flycast_rotate', 'no'))
    parser.set('config', 'rend.AnisotropicFiltering', _game_value(conf, ctx, 'flycast_anisotropic', '1'))
    parser.set('config', 'rend.PerStripSorting', 'yes' if _game_value(conf, ctx, 'flycast_sorting', '1') == '2' else 'no')
    parser.set('config', 'Dreamcast.Language', _game_value(conf, ctx, 'flycast_language', '1'))
    parser.set('config', 'Dreamcast.Region', _game_value(conf, ctx, 'flycast_region', '1'))
    parser.set('config', 'Dreamcast.AutoLoadState', _game_value(conf, ctx, 'flycast_loadstate', 'no'))
    parser.set('config', 'Dreamcast.AutoSaveState', _game_value(conf, ctx, 'flycast_savestate', 'no'))
    parser.set('config', 'Dreamcast.ForceWindowsCE', _game_value(conf, ctx, 'flycast_winCE', 'no'))
    parser.set('config', 'PerGameVmu', _game_value(conf, ctx, 'flycast_per_game_vmu', 'yes'))
    parser.set('config', 'aica.DSPEnabled', _game_value(conf, ctx, 'flycast_DSP', 'no'))
    parser.set('config', 'rend.CrossHairColor1', _game_value(conf, ctx, 'flycast_lightgun1_crosshair', _lightgun_color(1)))
    parser.set('config', 'rend.CrossHairColor2', _game_value(conf, ctx, 'flycast_lightgun2_crosshair', _lightgun_color(2)))
    parser.set('config', 'rend.CrossHairColor3', _game_value(conf, ctx, 'flycast_lightgun3_crosshair', _lightgun_color(3)))
    parser.set('config', 'rend.CrossHairColor4', _game_value(conf, ctx, 'flycast_lightgun4_crosshair', _lightgun_color(4)))

    if ctx.lightgun:
        for nplayer in range(1, max(1, min(4, len(ctx.controllers) or 1)) + 1):
            parser.set('input', f'device{nplayer}', '7')
            parser.set('input', f'device{nplayer}.1', '1')
            parser.set('input', f'device{nplayer}.2', '10')
    else:
        for controller in ctx.controllers:
            parser.set('input', f'device{controller.player}', '0')
            parser.set('input', f'device{controller.player}.1', '1')
            parser.set('input', f'device{controller.player}.2', _conf_value(conf, f'flycast_ctrl{controller.player}_pack', '1'))
            parser.set('input', f'maple_sdl_joystick_{controller.index}', str(controller.player - 1))

    if _conf_bool(conf, 'global.retroachievements'):
        parser.set('achievements', 'Enabled', 'yes')
        parser.set('achievements', 'HardcoreMode', _conf_value(conf, 'global.retroachievements.hardcore', 'no'))
        parser.set('achievements', 'Token', _conf_value(conf, 'global.retroachievements.token', ''))
        parser.set('achievements', 'UserName', _conf_value(conf, 'global.retroachievements.username', ''))
    else:
        parser.set('achievements', 'Enabled', 'no')

    with FLYCAST_EMU_CFG.open('w', encoding='utf-8') as fh:
        parser.write(fh)

    _log.info("Wrote Flycast config: %s", FLYCAST_EMU_CFG)

FLYCAST_GGPO_PORT = '19713'

def flycast_netplay_args(netplay: NetplaySession) -> list[str]:
    if not netplay.active:
        return []
    settings = {
        'GGPO': 'yes',
        'ActAsServer': 'yes' if netplay.mode == 'host' else 'no',
        'server': netplay.host,
        'EnableUPnP': 'yes',
    }
    return ['-config', ','.join(f'network:{key}={value}' for key, value in settings.items())]

def _launch_flycast(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('flycast')

    (SAVES / ctx.system).mkdir(parents=True, exist_ok=True)
    _write_flycast_config(ctx)
    _write_flycast_controller_mapping(ctx)

    conf = _load_hippos_conf()
    cmd = [str(bin_path), *flycast_netplay_args(ctx.netplay), str(ctx.rom)]
    _log.info("Launching flycast: %s", ' '.join(cmd))

    env = _build_game_env(conf, ctx)
    env['SDL_JOYSTICK_HIDAPI'] = '0'
    env['XDG_DATA_HOME'] = str(FLYCAST_SAVES.parent)
    env['FLYCAST_DATADIR'] = str(FLYCAST_SAVES.parent)
    FLYCAST_SAVES.mkdir(parents=True, exist_ok=True)
    result = _run_game_command(ctx, cmd, env)
    return result.returncode

FLYCAST_CONFIG_DIR = CONFIGS / 'flycast'
FLYCAST_SAVES      = SAVES / 'dreamcast' / 'flycast'
FLYCAST_EMU_CFG    = FLYCAST_CONFIG_DIR / 'emu.cfg'

register(Emulator('flycast', _launch_flycast, netplay_port=FLYCAST_GGPO_PORT, netplay_announce='frontend'))
