from __future__ import annotations

import configparser
from pathlib import Path

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _conf_value,
    _require_emulator_bin,
    _load_hippos_conf,
    _run_game_command,
)

from HipposPaths import CONFIGS, SAVES, SCREENSHOTS
from emulatorlauncher_registry import Emulator, register

def launch_mupen64plus(ctx: LaunchContext) -> int:
    conf = _load_hippos_conf()
    rom  = ctx.rom
    saves_dir   = SAVES / ctx.system
    cfg_dir     = CONFIGS / 'mupen64plus'
    saves_dir.mkdir(parents=True, exist_ok=True)
    cfg_dir.mkdir(parents=True, exist_ok=True)

    bin_path = _require_emulator_bin('mupen64plus')

    cfg_file = cfg_dir / 'mupen64plus-custom.ini'
    parser = configparser.ConfigParser(strict=False)
    if cfg_file.exists():
        parser.read(str(cfg_file))

    resolution = ctx.resolution or (1920, 1080)
    w, h = resolution
    video_plugin = _conf_value(conf, 'mupen64plus.video', 'gliden64')

    for section, pairs in {
        'Core': [
            ('Version',                '1.01'),
            ('ScreenshotPath',         str(SCREENSHOTS)),
            ('SaveStatePath',          str(saves_dir)),
            ('SaveSRAMPath',           str(saves_dir)),
            ('SharedDataPath',         str(cfg_dir)),
            ('SaveFilenameFormat',     '1000'),
        ],
        'Video-General': [
            ('ScreenWidth',  str(w)),
            ('ScreenHeight', str(h)),
            ('Fullscreen',   'False'),
            ('VerticalSync', 'True'),
        ],
        'Audio-SDL': [
            ('AUDIO_SYNC',              'True'),
            ('PRIMARY_BUFFER_SIZE',    '16384'),
            ('PRIMARY_BUFFER_TARGET',   '2048'),
            ('SECONDARY_BUFFER_SIZE',  '1024'),
        ],
    }.items():
        if not parser.has_section(section):
            parser.add_section(section)
        for k, v in pairs:
            if not parser.has_option(section, k):
                parser.set(section, k, v)

    with cfg_file.open('w') as f:
        parser.write(f)

    lib_dirs = [
        Path('/opt/emulators/mupen64plus/lib'),
        Path('/usr/lib/mupen64plus'),
        Path('/usr/local/lib/mupen64plus'),
    ]
    core_lib = None
    gfx_lib  = None
    for d in lib_dirs:
        if not d.exists():
            continue
        for candidate in d.glob('libmupen64plus.so*'):
            core_lib = candidate
        for name in (f'mupen64plus-video-{video_plugin}.so',
                     f'mupen64plus-video-gliden64.so',
                     f'mupen64plus-video-rice.so'):
            candidate = d / name
            if candidate.exists():
                gfx_lib = candidate
                break
        if core_lib:
            break

    cmd = [str(bin_path)]
    if core_lib:
        cmd += ['--corelib', str(core_lib)]
    if gfx_lib:
        cmd += ['--gfx', str(gfx_lib)]
    cmd += [
        '--configdir', str(cfg_dir),
        '--datadir',   str(cfg_dir),
        str(rom),
    ]

    env = _build_game_env(conf, ctx)
    return _run_game_command(ctx, cmd, env).returncode

register(Emulator('mupen64plus', launch_mupen64plus))
