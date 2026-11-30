from __future__ import annotations

import shutil
import struct
import zipfile
from pathlib import Path
from typing import Optional

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _require_emulator_bin,
    _load_hippos_conf,
    _log,
    _run_game_command,
    _dos_folder_program,
)

from HipposPaths import BIOS, CACHE, CONFIGS, SAVES
import hippos_win9x
from emulatorlauncher_registry import Emulator, register

def launch_dosbox_staging(ctx: LaunchContext) -> int:
    conf = _load_hippos_conf()
    rom  = ctx.rom
    (SAVES / ctx.system).mkdir(parents=True, exist_ok=True)

    bin_path = _require_emulator_bin('dosbox-staging', 'dosbox')

    cmd: list[str] = [str(bin_path), '--fullscreen']
    drive = rom if rom.is_dir() else rom.parent

    for cfg_name in ('dosbox.cfg', 'dosbox.conf'):
        cfg_file = drive / cfg_name
        if cfg_file.exists():
            cmd += ['--conf', str(cfg_file)]
            break

    cmd += [
        '--working-dir', str(drive),
        '-c', f'mount c "{drive}"',
        '-c', 'c:',
    ]

    if rom.is_dir():
        program = _dos_folder_program(rom)
        cmd += ['-c', program.name if program else 'dosbox.bat']
    else:
        cmd += ['-c', str(rom.name)]

    cmd.append('--exit')

    env = _build_game_env(conf, ctx)
    return _run_game_command(ctx, cmd, env).returncode

DOSBOX_X_NO_QUIT_WARNING = ['-set', 'dosbox quit warning=false']
WIN9X_CD_SUFFIXES = ('.cue', '.iso', '.chd')
WIN9X_CD_CACHE = CACHE / 'win98' / 'dosbox-x'
WIN9X_CONFIG = """[sdl]
fullscreen=true
output=opengl

[dosbox]
machine=svga_s3trio64
memsize=128

[cpu]
core=dynamic
cputype=pentium_mmx
cycles=max

[pci]
voodoo=true

[sblaster]
sbtype=sb16

[dos]
ver=7.1
"""

def _win9x_system_disk() -> Optional[Path]:
    base = hippos_win9x.base_image()
    if base is None:
        return None
    disk = SAVES / 'win98' / 'dosbox-x' / base.name
    if not disk.exists():
        disk.parent.mkdir(parents=True, exist_ok=True)
        _log.info("dosbox-x: copying %s to %s (first use)", base, disk)
        partial = disk.with_suffix(disk.suffix + '.part')
        shutil.copyfile(base, partial)
        partial.replace(disk)
    return disk

def _hdd_geometry(disk: Path) -> str:
    size = disk.stat().st_size
    sectors, heads = 63, 16 if size % (512 * 63 * 16) == 0 else 255
    with disk.open('rb') as image:
        mbr = image.read(512)
        for entry in range(446, 510, 16):
            if mbr[entry] == 0x80:
                image.seek(int.from_bytes(mbr[entry + 8:entry + 12], 'little') * 512)
                boot = image.read(512)
                if boot[510:512] == b'\x55\xaa':
                    sectors, heads = struct.unpack_from('<HH', boot, 24)
                break
    return f'512,{sectors},{heads},{size // (512 * sectors * heads)}'

def _win9x_game_cd(rom: Path) -> Optional[Path]:
    if rom.suffix.lower() in WIN9X_CD_SUFFIXES:
        return rom
    target = WIN9X_CD_CACHE / rom.stem
    if not target.is_dir():
        shutil.rmtree(WIN9X_CD_CACHE, ignore_errors=True)
        target.mkdir(parents=True)
        _log.info("dosbox-x: unpacking %s", rom.name)
        with zipfile.ZipFile(rom) as archive:
            archive.extractall(target)
    images = sorted(p for p in target.rglob('*') if p.suffix.lower() in WIN9X_CD_SUFFIXES)
    return next((p for p in images if p.suffix.lower() == '.cue'), images[0] if images else None)

def _launch_dosbox_x_win9x(ctx: LaunchContext, bin_path: Path) -> int:
    disk = _win9x_system_disk()
    if disk is None:
        _log.error("dosbox-x: no Windows 9x disk image (%s) in %s", ', '.join(hippos_win9x.IMAGE_PATTERNS), BIOS)
        return 1
    cd = _win9x_game_cd(ctx.rom)
    if cd is None:
        _log.error("dosbox-x: no CD image (%s) in %s", ', '.join(WIN9X_CD_SUFFIXES), ctx.rom)
        return 1
    generated = CACHE / 'win98' / 'dosbox-x.conf'
    generated.parent.mkdir(parents=True, exist_ok=True)
    generated.write_text(WIN9X_CONFIG + '\n[autoexec]\n'
                         f'imgmount 2 "{disk}" -fs none -size {_hdd_geometry(disk)} -ide 1m\n'
                         f'imgmount d "{cd}" -t iso -ide 2m\n'
                         'boot -l c\n')
    cmd = [str(bin_path), '-fastbioslogo', *DOSBOX_X_NO_QUIT_WARNING, '-conf', str(generated)]
    user_conf = CONFIGS / 'dosbox' / 'dosboxx-win98.conf'
    if user_conf.exists():
        cmd += ['-conf', str(user_conf)]
    env = _build_game_env(_load_hippos_conf(), ctx)
    return _run_game_command(ctx, cmd, env).returncode

def launch_dosbox_x(ctx: LaunchContext) -> int:
    conf = _load_hippos_conf()
    rom  = ctx.rom
    (SAVES / ctx.system).mkdir(parents=True, exist_ok=True)

    bin_path = _require_emulator_bin('dosbox-x')
    if ctx.system == 'win98':
        return _launch_dosbox_x_win9x(ctx, bin_path)

    cfg_dir = CONFIGS / 'dosbox'
    cfg_dir.mkdir(parents=True, exist_ok=True)
    custom_cfg = cfg_dir / 'dosboxx-custom.conf'

    base_cfg = rom.parent / 'dosbox.cfg'
    if base_cfg.exists() and not custom_cfg.exists():
        shutil.copy2(base_cfg, custom_cfg)

    if not custom_cfg.exists():
        custom_cfg.write_text('[sdl]\noutput=opengl\n\n[autoexec]\n')

    aut = rom.parent / 'dosbox.aut'
    if aut.exists():
        existing = custom_cfg.read_text()
        if '[autoexec]' in existing:
            existing = existing.rstrip() + '\n' + aut.read_text()
            custom_cfg.write_text(existing)

    cmd = [
        str(bin_path),
        '-fastbioslogo', '-exit', *DOSBOX_X_NO_QUIT_WARNING,
        '-conf', str(custom_cfg),
        '-c', f'mount c "{rom.parent}"',
        '-c', 'c:',
        '-c', str(rom.name if not rom.is_dir() else 'dosbox.bat'),
    ]

    env = _build_game_env(conf, ctx)
    return _run_game_command(ctx, cmd, env).returncode

register(Emulator('dosbox', launch_dosbox_staging, binaries=('dosbox',), hotkeys='dosbox-staging'))
register(Emulator('dosbox-x', launch_dosbox_x, binaries=('dosbox-x',)))
register(Emulator('dosbox_staging', launch_dosbox_staging, binaries=('dosbox-staging', 'dosbox_staging', 'dosbox'), packages=('dosbox-staging',), hotkeys='dosbox-staging'))
register(Emulator('dosbox-staging', launch_dosbox_staging, binaries=('dosbox',)))
register(Emulator('dosboxx', launch_dosbox_x, binaries=('dosbox-x', 'dosboxx'), packages=('dosbox-x',), hotkeys='dosbox-x'))
