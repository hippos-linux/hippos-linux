from __future__ import annotations

import zipfile
from pathlib import Path

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _load_hippos_conf,
    _run_game_command,
    _require_emulator_bin,
)

from emulatorlauncher_registry import Emulator, register

def _clk_media(rom: Path) -> Path:
    if not zipfile.is_zipfile(rom):
        return rom
    extract_dir = Path('/tmp/clk') / rom.stem
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(rom) as archive:
        archive.extractall(extract_dir)
        return extract_dir / sorted(archive.namelist())[0]

def launch_clk(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('clksignal', 'clk')
    if ctx.rom.is_dir():
        return 1
    conf = _load_hippos_conf()
    cmd: list[str] = [str(bin_path), str(_clk_media(ctx.rom)), '--rompath=/userdata/bios/']
    if ctx.system in CLK_SVIDEO_SYSTEMS:
        cmd.append('--output=SVideo')
    if ctx.system in CLK_RGB_SYSTEMS:
        cmd.append('--output=RGB')
    if ctx.system in CLK_QUICKLOAD_SYSTEMS:
        cmd.append('--accelerate-media-loading')
    env = _build_game_env(conf, ctx)
    result = _run_game_command(ctx, cmd, env)
    return result.returncode

CLK_QUICKLOAD_SYSTEMS = {'amstradcpc', 'archimedes', 'electron', 'msx1', 'msx2', 'oricatmos', 'zxspectrum'}
CLK_SVIDEO_SYSTEMS = {'colecovision', 'mastersystem'}
CLK_RGB_SYSTEMS = {'amstradcpc', 'atarist', 'electron', 'enterprise', 'msx1', 'msx2', 'oricatmos', 'zxspectrum'}

register(Emulator('clk', launch_clk, binaries=('clksignal', 'clk')))
