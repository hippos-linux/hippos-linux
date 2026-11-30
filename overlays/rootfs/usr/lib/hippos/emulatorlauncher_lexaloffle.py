from __future__ import annotations

from dataclasses import replace

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _load_hippos_conf,
    _log,
    _run_game_command,
    generate_sdl_game_controller_config,
)

from HipposPaths import BIOS, USERDATA
from emulatorlauncher_registry import Emulator, register

def launch_lexaloffle(ctx: LaunchContext) -> int:
    system = ctx.system
    if system == 'pico8':
        bin_path = BIOS / 'pico-8' / 'pico8'
        controllers_file = USERDATA / '.lexaloffle' / 'pico-8' / 'sdl_controllers.txt'
        roms_dir = USERDATA / 'roms' / 'pico8'
        ld_lib = BIOS / 'pico-8'
    else:
        bin_path = BIOS / 'voxatron' / 'vox'
        controllers_file = USERDATA / '.lexaloffle' / 'Voxatron' / 'sdl_controllers.txt'
        roms_dir = USERDATA / 'roms' / 'voxatron'
        ld_lib = BIOS / 'voxatron'

    if not bin_path.exists():
        if system == 'pico8':
            from emulatorlauncher_retroarch import launch_libretro
            _log.info("PICO-8 not found at %s; using the retro8 core", bin_path)
            return launch_libretro(replace(ctx, emulator='retroarch', core='retro8'))
        _log.error("Lexaloffle binary not found at %s (user must provide)", bin_path)
        return 1

    controllers_file.parent.mkdir(parents=True, exist_ok=True)
    controllers_file.write_text(generate_sdl_game_controller_config(ctx.controllers))

    conf = _load_hippos_conf()
    cmd: list[str] = [str(bin_path), '-windowed', '0']

    rombase = ctx.rom.stem
    if ctx.rom.suffix.lower() == '.m3u':
        lines = ctx.rom.read_text(encoding='utf-8').splitlines()
        if lines:
            target = ctx.rom.parent / lines[0].strip()
            cmd += ['-root_path', str(target.parent), '-run', str(target)]
        else:
            cmd += ['-root_path', str(roms_dir)]
    elif rombase.lower() in ('splore', 'console'):
        cmd += ['-root_path', str(roms_dir), '-splore']
    else:
        cmd += ['-root_path', str(roms_dir), '-run', str(ctx.rom)]

    env = _build_game_env(conf, ctx)
    existing_ld = env.get('LD_LIBRARY_PATH', '')
    env['LD_LIBRARY_PATH'] = f"{ld_lib}:{existing_ld}" if existing_ld else str(ld_lib)
    result = _run_game_command(ctx, cmd, env)
    return result.returncode

register(Emulator('lexaloffle', launch_lexaloffle))
register(Emulator('lexaloffle-pico8', launch_lexaloffle))
register(Emulator('lexaloffle-voxatron', launch_lexaloffle))
