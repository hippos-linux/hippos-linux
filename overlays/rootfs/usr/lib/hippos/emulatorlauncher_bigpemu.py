from __future__ import annotations

import json

from emulatorlauncher_shared import (
    _game_value,
    LaunchContext,
    _build_game_env,
    _require_emulator_bin,
    _load_es_input_configs,
    _load_hippos_conf,
    _pick_es_profile,
    _run_game_command,
)

from HipposPaths import CONFIGS, SAVES
from emulatorlauncher_registry import Emulator, register

_BIGPEMU_P1_BTNS: list[tuple[str, str]] = [
    ('y', 'C'), ('b', 'B'), ('a', 'A'), ('select', 'Pause'), ('start', 'Option'),
    ('up', 'Pad-Up'), ('down', 'Pad-Down'), ('left', 'Pad-Left'), ('right', 'Pad-Right'),
    ('pageup', 'Numpad-4'), ('x', 'Numpad-5'), ('pagedown', 'Numpad-6'),
    ('l3', 'Asterick'), ('r3', 'Pound'),
    ('joystick1left', 'Analog-0-left'), ('joystick1up', 'Analog-0-up'),
    ('joystick2left', 'Analog-1-left'), ('joystick2up', 'Analog-1-up'),
]

_BIGPEMU_AXIS_IDS: dict[str, int] = {
    'joystick1left': 128, 'joystick1up': 129, 'joystick2left': 131, 'joystick2up': 132,
}

def _bigpemu_binding(guid: str, input_id: int, input_type: str, value: float = 0.0) -> dict:
    return {'DeviceGuid': guid, 'InputID': input_id, 'InputType': input_type, 'Value': value}

def launch_bigpemu(ctx: LaunchContext) -> int:
    conf      = _load_hippos_conf()
    profiles  = _load_es_input_configs()
    saves_dir = SAVES / ctx.system
    cfg_dir   = CONFIGS / 'bigpemu'
    saves_dir.mkdir(parents=True, exist_ok=True)
    cfg_dir.mkdir(parents=True, exist_ok=True)

    bin_path = _require_emulator_bin('bigpemu')

    cfg_file = cfg_dir / 'BigPEmuConfig.bigpcfg'

    preserved: dict = {}
    if cfg_file.exists():
        try:
            existing = json.loads(cfg_file.read_text())
            for k in ('BootROM', 'CDBIOS', 'ScreenEffect'):
                if k in existing.get('BigPEmuConfig', {}):
                    preserved[k] = existing['BigPEmuConfig'][k]
        except Exception:
            pass
        cfg_file.unlink(missing_ok=True)

    w, h = ctx.resolution if ctx.resolution else (1920, 1080)

    cfg: dict = {'BigPEmuConfig': {}}
    cfg['BigPEmuConfig']['Video'] = {
        'DisplayMode': 2, 'ScreenScaling': 5,
        'DisplayWidth': w, 'DisplayHeight': h,
        'VSync': int(_game_value(conf, ctx, 'bigpemu_vsync', '1')),
        'ScreenAspect': int(_game_value(conf, ctx, 'bigpemu_ratio', '2')),
        'LockAspect': 1,
        'ScreenFilter': int(_game_value(conf, ctx, 'bigpemu_screenfilter', '0')),
    }

    inp: dict = {
        'DeviceCount': len(ctx.controllers),
        'AnalDeadMice': 0.25, 'AnalToDigi': 0.25, 'AnalExpo': 0.0,
        'InputVer': 2, 'InputPluginVer': 666,
    }
    for nplayer, ctrl in enumerate(ctx.controllers[:8]):
        profile  = _pick_es_profile(profiles, ctrl)
        bindings: list[dict] = []
        device: dict = {
            'DeviceType': 0, 'InvertAnally': 0,
            'RotaryScale': 0.5, 'HeadTrackerScale': 8.0,
            'HeadTrackerSpring': 0, 'Bindings': bindings,
        }
        inp[f'Device{nplayer}'] = device

        if profile:
            for es_name, _ in _BIGPEMU_P1_BTNS:
                binding = profile.inputs.get(es_name)
                if binding is None:
                    bindings.append({})
                    if es_name.startswith(('joystick1', 'joystick2')):
                        bindings.append({})
                    continue
                raw_id = _BIGPEMU_AXIS_IDS.get(es_name, binding.code)
                if es_name.startswith(('joystick1', 'joystick2')):
                    bindings.append(_bigpemu_binding(ctrl.guid, raw_id, 'axis', 1.0))
                    bindings.append(_bigpemu_binding(ctrl.guid, raw_id, 'axis', -1.0))
                else:
                    bindings.append(_bigpemu_binding(ctrl.guid, binding.code,
                                                     'button' if binding.type == 'button' else 'axis'))

    cfg['BigPEmuConfig']['Input'] = inp
    cfg['BigPEmuConfig']['ScriptsEnabled'] = []
    cfg['BigPEmuConfig']['ScriptSettings'] = {}
    cfg['BigPEmuConfig'].update(preserved)

    cfg_file.write_text(json.dumps(cfg, indent=4))

    cmd = [str(bin_path), str(ctx.rom), '-cfgpathabs', str(cfg_file)]
    env = _build_game_env(conf, ctx)
    env['XDG_CONFIG_HOME'] = str(cfg_dir)
    env['XDG_DATA_HOME']   = str(saves_dir)
    env['SDL_JOYSTICK_HIDAPI'] = '0'
    return _run_game_command(ctx, cmd, env).returncode

register(Emulator('bigpemu', launch_bigpemu))
