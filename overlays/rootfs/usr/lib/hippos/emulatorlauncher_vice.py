from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _conf_bool,
    _load_hippos_conf,
    _run_game_command,
    _require_emulator_bin_in_package,
)

from HipposPaths import SAVES
from emulatorlauncher_vice_controllers import configure_vice_joysticks
from emulatorlauncher_registry import Emulator, register

_VICE_BORDER_OPTION: dict[str, str] = {
    'x64':     '-VICIIborders',
    'x64sc':   '-VICIIborders',
    'x64dtv':  '-VICIIborders',
    'xscpu64': '-VICIIborders',
    'x128':    '-VICIIborders',
    'xcbm5x0': '-VICIIborders',
    'xvic':    '-VICborders',
    'xplus4':  '-TEDborders',
}

_VICE_BORDER_NONE = '3'

def launch_vice(ctx: LaunchContext) -> int:
    binary = ctx.core or 'x64'
    bin_path = _require_emulator_bin_in_package('vice', binary)
    (SAVES / ctx.system).mkdir(parents=True, exist_ok=True)
    conf = _load_hippos_conf()
    cmd = [str(bin_path), *configure_vice_joysticks(ctx, binary)]
    border_option = _VICE_BORDER_OPTION.get(binary)
    if border_option and _conf_bool(conf, f'{ctx.system}.noborder'):
        cmd += [border_option, _VICE_BORDER_NONE]
    cmd.append(str(ctx.rom))
    env = _build_game_env(conf, ctx)
    result = _run_game_command(ctx, cmd, env)
    return result.returncode

register(Emulator('vice', launch_vice, binaries=('x64', 'x64sc', 'xscpu64', 'xvic', 'x128', 'x64dtv', 'xplus4', 'xpet')))
