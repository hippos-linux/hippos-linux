from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _conf_value,
    _require_emulator_bin,
    _load_hippos_conf,
    _run_game_command,
)

from HipposPaths import BIOS, CONFIGS, SAVES, SCREENSHOTS
from emulatorlauncher_registry import Emulator, register

def launch_scummvm(ctx: LaunchContext) -> int:
    conf = _load_hippos_conf()
    rom  = ctx.rom
    saves_dir   = SAVES / 'scummvm'
    extra_dir   = BIOS / 'scummvm' / 'extra'
    cfg_dir     = CONFIGS / 'scummvm'
    for directory in (saves_dir, extra_dir, cfg_dir, SCREENSHOTS):
        directory.mkdir(parents=True, exist_ok=True)

    bin_path = _require_emulator_bin('scummvm')

    ini = cfg_dir / 'scummvm.ini'
    if not ini.exists():
        ini.write_text('[scummvm]\ngui_browser_native=false\n')

    renderer = _conf_value(conf, 'scummvm.renderer', 'opengl')
    scaler   = _conf_value(conf, 'scummvm.scaler', 'normal')
    lang     = _conf_value(conf, f'{ctx.system}.language', '')

    p1 = next((c for c in ctx.controllers if c.player == 1), None)

    cmd = [
        str(bin_path),
        '-f',
        f'--renderer={renderer}',
        f'--scaler={scaler}',
        f'--screenshotpath={SCREENSHOTS}',
        f'--extrapath={extra_dir}',
        f'--savepath={saves_dir}',
        f'--config={ini}',
    ]

    if lang:
        cmd += ['-q', lang]
    if p1 is not None:
        cmd += [f'--joystick={p1.index}']

    if rom.suffix.lower() == '.scummvm':
        game_id = rom.read_text(encoding='utf-8', errors='replace').strip() or rom.stem
        cmd += [f'--path={rom.parent}', game_id]
    elif rom.is_dir():
        cmd += [f'--path={rom}', '--auto-detect']
    else:
        cmd += [f'--path={rom.parent}', '--auto-detect']

    env = _build_game_env(conf, ctx)
    return _run_game_command(ctx, cmd, env).returncode

register(Emulator('scummvm', launch_scummvm, binaries=('scummvm',)))
