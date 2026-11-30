from __future__ import annotations

from emulatorlauncher_shared import (
    _game_value,
    LaunchContext,
    _build_game_env,
    _load_hippos_conf,
    _run_game_command,
    _require_emulator_bin,
)

from HipposPaths import SAVES
from emulatorlauncher_registry import Emulator, register

def launch_x16emu(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('x16emu')
    conf = _load_hippos_conf()
    romdir = ctx.rom.parent
    cmd: list[str] = [
        str(bin_path),
        '-rom', '/userdata/bios/commanderx16/rom.bin',
        '-fsroot', str(romdir),
        '-ram', '2048',
        '-rtc',
    ]
    if ctx.rom.suffix == '.img':
        cmd += ['-sdcard', str(ctx.rom)]
    elif ctx.rom.suffix == '.bas':
        cmd += ['-bas', str(ctx.rom)]
    else:
        cmd += ['-prg', str(ctx.rom), '-run']
    autorun_cmd = romdir / 'autorun.cmd'
    if autorun_cmd.exists():
        cmd += ['-bas', str(autorun_cmd)]
    cmd += ['-scale', _game_value(conf, ctx, 'x16emu_scale', '2')]
    if (quality := _game_value(conf, ctx, 'x16emu_quality', '')):
        cmd += ['-quality', quality]
    if _game_value(conf, ctx, 'x16emu_ratio', '') == '16:9':
        cmd.append('-widescreen')
    for nplayer, _ in enumerate(ctx.controllers[:4], start=1):
        cmd.append(f'-joy{nplayer}')
    (SAVES / 'x16').mkdir(parents=True, exist_ok=True)
    env = _build_game_env(conf, ctx)
    env['XDG_DATA_HOME'] = str(SAVES / 'x16')
    result = _run_game_command(ctx, cmd, env)
    return result.returncode

register(Emulator('x16emu', launch_x16emu, binaries=('x16emu',)))
