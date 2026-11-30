from __future__ import annotations

import shlex
from pathlib import Path

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _conf_bool,
    _conf_value,
    _load_es_input_configs,
    _load_hippos_conf,
    _pick_es_profile,
    _run_game_command,
    _require_emulator_bin,
)

from HipposPaths import CONFIGS, SAVES, USERDATA
from emulatorlauncher_registry import Emulator, register

_GZDOOM_JOY_BINDINGS: dict[str, str] = {
    'b':        '+use',
    'x':        '+jump',
    'pageup':   'weapnext',
    'pagedown': 'weapprev',
    'l3':       'crouch',
    'start':    'menu_main',
    'select':   'pause',
}

_GZDOOM_JOY_AUTOMAP_BINDINGS: dict[str, str] = {
    'a':        'am_clearmarks',
    'b':        'am_setmark',
    'y':        'am_togglefollow',
    'pageup':   'am_zoomin',
    'pagedown': 'am_zoomout',
}

def _gzdoom_ini_set(sections: dict, section: str, key: str, value: str) -> None:
    sections.setdefault(section, {})[key] = value

def _gzdoom_ini_set_if_missing(sections: dict, section: str, key: str, value: str) -> None:
    sections.setdefault(section, {}).setdefault(key, value)

def _gzdoom_read_ini(path: Path) -> dict[str, dict[str, str]]:
    sections: dict[str, dict[str, str]] = {}
    current: str = ''
    if not path.exists():
        return sections
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
        s = line.strip()
        if s.startswith('[') and s.endswith(']'):
            current = s
            sections.setdefault(current, {})
        elif current and '=' in s:
            k, _, v = s.partition('=')
            sections[current][k.strip()] = v.strip()
    return sections

def _gzdoom_write_ini(path: Path, sections: dict[str, dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8') as f:
        for sec, kv in sections.items():
            f.write(f'{sec}\n')
            for k, v in kv.items():
                f.write(f'{k}={v}\n')
            f.write('\n')

def launch_gzdoom(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('gzdoom')
    (SAVES / ctx.system).mkdir(parents=True, exist_ok=True)
    conf    = _load_hippos_conf()
    profiles = _load_es_input_configs()
    cfg_dir = CONFIGS / 'gzdoom'
    cfg_dir.mkdir(parents=True, exist_ok=True)

    ini_path    = cfg_dir / 'gzdoom.ini'
    script_path = cfg_dir / 'gzdoom.cfg'
    logs_dir    = USERDATA / 'system' / 'logs'
    logs_dir.mkdir(parents=True, exist_ok=True)

    gz_api = _conf_value(conf, 'gz_api', '0')
    if gz_api == '3':
        api_cfg = 'gl_es 1\nvid_preferbackend 3\ngles_use_mapped_buffer true\n'
    else:
        api_cfg = f'vid_preferbackend {gz_api}\n'

    show_fps = _conf_bool(conf, 'show_fps', False)
    script_path.write_text(
        f'logfile "{logs_dir / "gzdoom.log"}"\n'
        f'vid_fps {"true" if show_fps else "false"}\n'
        + api_cfg +
        'echo HIPPOS\n',
        encoding='utf-8',
    )

    sections = _gzdoom_read_ini(ini_path)

    _gzdoom_ini_set(sections, '[GlobalSettings]', 'vid_vsync', _conf_value(conf, 'gz_vsync', 'false'))
    _gzdoom_ini_set(sections, '[GlobalSettings]', 'use_joystick', 'true')

    rom_parent = str(ctx.rom.parent)
    for sec in ('[IWADSearch.Directories]', '[FileSearch.Directories]'):
        existing_vals = set(sections.get(sec, {}).values())
        if f'Path={rom_parent}' not in existing_vals:
            idx = len(sections.get(sec, {}))
            _gzdoom_ini_set_if_missing(sections, sec, f'Path_{idx}', rom_parent)

    for p in ['/usr/share/gzdoom/soundfonts', '/usr/share/gzdoom/fm_banks',
              str(cfg_dir / 'soundfonts'), str(cfg_dir / 'fm_banks')]:
        _gzdoom_ini_set_if_missing(sections, '[SoundfontSearch.Directories]', f'Path_{p}', p)

    for bind_sec in ('[Doom.Bindings]', '[Doom.AutomapBindings]'):
        sections.setdefault(bind_sec, {})
        sections[bind_sec] = {k: v for k, v in sections[bind_sec].items()
                               if not k.startswith('Joy')}

    if ctx.controllers:
        p1 = ctx.controllers[0]
        profile = _pick_es_profile(profiles, p1)
        for i in range(len(ctx.controllers)):
            _gzdoom_ini_set(sections, f'[Joy:JS:{i}]', 'Enabled', '1' if i == 0 else '0')

        if profile:
            for inp in profile.inputs.values():
                if inp.type != 'button':
                    continue
                joynum = inp.code + 1
                if inp.name in _GZDOOM_JOY_BINDINGS:
                    _gzdoom_ini_set(sections, '[Doom.Bindings]',
                                    f'Joy{joynum}', _GZDOOM_JOY_BINDINGS[inp.name])
                if inp.name in _GZDOOM_JOY_AUTOMAP_BINDINGS:
                    _gzdoom_ini_set(sections, '[Doom.AutomapBindings]',
                                    f'Joy{joynum}', _GZDOOM_JOY_AUTOMAP_BINDINGS[inp.name])

    _gzdoom_write_ini(ini_path, sections)

    w, h = ctx.resolution if ctx.resolution else (1920, 1080)

    if ctx.rom.suffix == '.gzdoom':
        wad_args = shlex.split(ctx.rom.read_text(encoding='utf-8'))
        cmd = [str(bin_path)] + wad_args
    else:
        cmd = [str(bin_path), '-iwad', ctx.rom.name]

    cmd += ['-exec', str(script_path), '-width', str(w), '-height', str(h)]

    env = _build_game_env(conf, ctx)
    env['SDL_JOYSTICK_HIDAPI'] = '0'
    result = _run_game_command(ctx, cmd, env, cwd=ctx.rom.parent)
    return result.returncode

register(Emulator('gzdoom', launch_gzdoom))
