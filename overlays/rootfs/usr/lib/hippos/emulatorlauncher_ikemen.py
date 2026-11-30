from __future__ import annotations

import json

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _require_emulator_bin,
    _load_hippos_conf,
    _run_game_command,
)

from emulatorlauncher_registry import Emulator, register

_IKEMEN_KEYMAPPING = [
    {'Joystick': -1, 'Buttons': ['UP','DOWN','LEFT','RIGHT','a','s','d','z','x','c','RETURN','f','v','q']},
    {'Joystick': -1, 'Buttons': ['KP_8','KP_5','KP_4','KP_6','p','LBRACKET','RBRACKET','SEMICOLON','QUOTE','BACKSLASH','SLASH','o','l','PERIOD']},
    {'Joystick': -1, 'Buttons': ['Not used']*14},
    {'Joystick': -1, 'Buttons': ['Not used']*14},
]

def launch_ikemen(ctx: LaunchContext) -> int:
    conf = _load_hippos_conf()
    rom  = ctx.rom
    game_dir = rom if rom.is_dir() else rom.parent

    bin_path = _require_emulator_bin('Ikemen_GO', 'ikemen')

    cfg_path = game_dir / 'save' / 'config.json'
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        cfg = json.loads(cfg_path.read_text()) if cfg_path.exists() else {}
    except Exception:
        cfg = {}

    joymapping = [
        {'Joystick': ctrl.index, 'Buttons': ['Not used'] * 14}
        for ctrl in ctx.controllers[:4]
    ]
    while len(joymapping) < 4:
        joymapping.append({'Joystick': len(joymapping), 'Buttons': ['Not used'] * 14})

    cfg['KeyConfig']      = _IKEMEN_KEYMAPPING
    cfg['JoystickConfig'] = joymapping
    cfg['Fullscreen']     = True

    cfg_path.write_text(json.dumps(cfg, indent=2))

    cmd = [str(bin_path), '-f']
    env = _build_game_env(conf, ctx)
    return _run_game_command(ctx, cmd, env, cwd=game_dir).returncode

register(Emulator('ikemen', launch_ikemen, binaries=('Ikemen_GO', 'ikemen')))
