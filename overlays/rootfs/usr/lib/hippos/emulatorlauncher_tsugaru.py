from __future__ import annotations

from emulatorlauncher_shared import (
    _game_bool,
    _game_value,
    LaunchContext,
    _build_game_env,
    _load_hippos_conf,
    _run_game_command,
    _require_emulator_bin,
)

from HipposPaths import BIOS
from emulatorlauncher_registry import Emulator, register

def launch_tsugaru(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('Tsugaru_CUI', 'tsugaru')
    conf = _load_hippos_conf()
    cmd: list[str] = [str(bin_path), str(BIOS / 'fmtowns'), '-FULLSCREEN', '-NOHIGHRESPCM', '-NOWAITBOOT', '-AUTOSCALE', '-MAINTAINASPECT', '-HIGHRES', '-GAMEPORT0', 'KEY', '-KEYBOARD', 'DIRECT', '-PAUSEKEY', 'F10']
    if (cdrom_speed := _game_value(conf, ctx, 'cdrom_speed', 'auto')) != 'auto':
        cmd += ['-CDSPEED', cdrom_speed]
    if _game_bool(conf, ctx, '386dx', False):
        cmd.append('-PRETEND386DX')
    if ctx.rom.suffix.lower() in TSUGARU_CD_SYSTEMS:
        cmd += ['-CD', str(ctx.rom)]
    else:
        cmd += ['-FD0', str(ctx.rom)]
    env = _build_game_env(conf, ctx)
    result = _run_game_command(ctx, cmd, env)
    return result.returncode

TSUGARU_CD_SYSTEMS = {'.iso', '.cue', '.bin'}

register(Emulator('tsugaru', launch_tsugaru, binaries=('Tsugaru_CUI', 'tsugaru')))
