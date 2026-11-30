from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _load_es_input_configs,
    _load_hippos_conf,
    _log,
    _pick_es_profile,
    _run_game_command,
    _require_emulator_bin,
)

from HipposPaths import CONFIGS
from emulatorlauncher_registry import Emulator, register

def _solarus_key_val(binding, reverse: bool = False) -> str:
    if binding.type == 'button':
        return f'button {binding.code}'
    if binding.type == 'hat':
        dirs = {1: 'up', 2: 'right', 4: 'down', 8: 'left'}
        return f'hat 0 {dirs.get(abs(binding.value), "up")}'
    if binding.type == 'axis':
        if (reverse and binding.value < 0) or (not reverse and binding.value > 0):
            return f'axis {binding.code} +'
        return f'axis {binding.code} -'
    return ''

def launch_solarus(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('solarus-run', 'solarus')
    conf = _load_hippos_conf()
    config_dir = CONFIGS / 'solarus'
    config_dir.mkdir(parents=True, exist_ok=True)

    keymapping = {
        'action': 'a',    'attack': 'b',    'item1': 'y',  'item2': 'x',
        'pause':  'start',
        'right':  'right', 'up': 'up', 'left': 'left', 'down': 'down',
    }
    reverse_axis = {'up': 'down', 'left': 'right'}

    profiles = _load_es_input_configs()
    pads_file = config_dir / 'pads.ini'
    with pads_file.open('w', encoding='ascii') as fh:
        p1 = next((c for c in ctx.controllers if c.player == 1), None)
        if p1:
            profile = _pick_es_profile(profiles, p1)
            if profile:
                for key, es_name in keymapping.items():
                    binding = profile.inputs.get(es_name)
                    if binding is None:
                        continue
                    fh.write(f'{key}={_solarus_key_val(binding, False)}\n')
                    if key in reverse_axis and binding.type == 'axis':
                        fh.write(f'{reverse_axis[key]}={_solarus_key_val(binding, True)}\n')

    cmd: list[str] = [str(bin_path), '-fullscreen=yes', '-cursor-visible=no', '-lua-console=no']
    if ctx.controllers:
        p1_profile = _pick_es_profile(profiles, ctx.controllers[0]) if profiles else None
        hotkey = p1_profile.inputs.get('hotkey') if p1_profile else None
        start  = p1_profile.inputs.get('start')  if p1_profile else None
        if hotkey and start:
            cmd.append(f'-quit-combo={hotkey.code}+{start.code}')
        else:
            cmd.append('-quit-combo=0+1')
    cmd.append(str(ctx.rom))
    _log = __import__('logging').getLogger('hippos.emulatorlauncher')
    _log.info("Launching solarus: %s", ' '.join(cmd))
    env = _build_game_env(conf, ctx)
    env['SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS'] = '0'
    result = _run_game_command(ctx, cmd, env)
    return result.returncode

register(Emulator('solarus-engine', launch_solarus, hotkeys='solarus'))
register(Emulator('solarus', launch_solarus, binaries=('solarus-run', 'solarus'), packages=('solarus-engine',), writes_to_rom=True))
