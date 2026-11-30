from __future__ import annotations

from pathlib import Path

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _game_value,
    _load_effective_hippos_conf,
    _load_es_input_configs,
    _pick_es_profile,
    _run_game_command,
    _require_emulator_bin,
)

from HipposPaths import ROMS, SAVES
from emulatorlauncher_sonicretro import _write_ini
from emulatorlauncher_registry import Emulator, register

CGENIUS_SAVES = SAVES / 'cgenius'
CGENIUS_ROMS = ROMS / 'cgenius'
CGENIUS_RENDER_SIZES = {'200': ('320', '200'), '240': ('320', '240'), '360': ('640', '360'), '480': ('640', '480')}
CGENIUS_ACTIONS = {
    'a': 'Fire',
    'b': 'Jump',
    'x': 'Status',
    'y': 'Pogo',
    'pageup': 'Camlead',
    'pagedown': 'Run',
    'up': 'Up',
    'down': 'Down',
    'left': 'Left',
    'right': 'Right',
}

def _cgenius_binding(joystick: int, binding) -> str:
    if binding.type == 'hat':
        return f'Joy{joystick}-H{binding.value}'
    return f'Joy{joystick}-{binding.type[0].upper()}{binding.code}'

def _write_cgenius_config(ctx: LaunchContext, conf: dict[str, str]) -> None:
    width, height = CGENIUS_RENDER_SIZES.get(_game_value(conf, ctx, 'cgenius_render', '200'), CGENIUS_RENDER_SIZES['200'])
    values = {
        'FileHandling': {
            'EnableLogfile': 'false',
            'SearchPath1': str(CGENIUS_ROMS),
            'SearchPath2': str(CGENIUS_ROMS / 'games'),
        },
        'Video': {
            'fullscreen': 'true',
            'aspect': _game_value(conf, ctx, 'cgenius_aspect', '4:3'),
            'filter': _game_value(conf, ctx, 'cgenius_filter', '1'),
            'OGLfilter': _game_value(conf, ctx, 'cgenius_quality', 'nearest'),
            'ShowCursor': 'false',
        },
        **{engine: {'gameWidth': width, 'gameHeight': height} for engine in ('Launcher', 'Vorticon', 'Galaxy', 'Cosmos')},
    }
    profiles = _load_es_input_configs()
    for ctrl in ctx.controllers[:4]:
        if (profile := _pick_es_profile(profiles, ctrl)) is not None:
            values[f'input{ctrl.index}'] = {
                action: _cgenius_binding(ctrl.index, binding)
                for es_name, action in CGENIUS_ACTIONS.items()
                if (binding := profile.inputs.get(es_name)) is not None
            }
    _write_ini(CGENIUS_SAVES / 'cgenius.cfg', values)

def launch_cgenius(ctx: LaunchContext) -> int:
    binary = _require_emulator_bin('cgenius')
    conf = _load_effective_hippos_conf()
    env = _build_game_env(conf, ctx)
    env['SDL_JOYSTICK_HIDAPI'] = '0'
    CGENIUS_SAVES.mkdir(parents=True, exist_ok=True)
    home_link = Path(env['HOME']) / '.CommanderGenius'
    if home_link.is_symlink() or not home_link.exists():
        home_link.unlink(missing_ok=True)
        home_link.symlink_to(CGENIUS_SAVES, target_is_directory=True)
    _write_cgenius_config(ctx, conf)
    game_dir = ctx.rom if ctx.rom.is_dir() else ctx.rom.parent
    system_dir = next((parent for parent in game_dir.parents if parent.name == CGENIUS_ROMS.name), None)
    if system_dir is not None:
        game_dir = game_dir.relative_to(system_dir)
    return _run_game_command(ctx, [str(binary), f'dir={game_dir}'], env, cwd=binary.parent).returncode

register(Emulator('cgenius', launch_cgenius, binaries=('CGeniusExe',)))
