from __future__ import annotations

import zipfile
from pathlib import Path

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _conf_value,
    _require_emulator_bin,
    _load_hippos_conf,
    _run_game_command,
)

from HipposPaths import BIOS, CONFIGS, SAVES
from emulatorlauncher_registry import Emulator, register

_FSUAE_MODELS = {
    'A500':  'A500',  'A500+': 'A500+', 'A600': 'A600',
    'A1000': 'A1000', 'A3000': 'A3000', 'A1200': 'A1200',
    'A4000': 'A4000', 'CD32':  'CD32',  'CDTV': 'CDTV',
}

def _fsuae_floppy_list(rom: Path) -> list[Path]:
    if not rom.is_dir() and zipfile.is_zipfile(rom):
        tmp = Path('/tmp/fsuae') / rom.stem
        tmp.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(rom) as z:
            z.extractall(tmp)
        rom = tmp

    if rom.is_dir():
        return sorted(p for p in rom.iterdir()
                      if p.suffix.lower() in ('.adf', '.adz', '.dms', '.fdi', '.ipf'))

    stem = rom.stem
    base = stem.rstrip('0123456789')
    siblings = sorted(p for p in rom.parent.iterdir()
                      if p.stem.startswith(base) and p.suffix == rom.suffix)
    return siblings if len(siblings) > 1 else [rom]

def launch_fsuae(ctx: LaunchContext) -> int:
    conf = _load_hippos_conf()
    rom  = ctx.rom
    cfg_dir   = CONFIGS / 'fs-uae'
    saves_dir = SAVES / ctx.system
    cfg_dir.mkdir(parents=True, exist_ok=True)
    saves_dir.mkdir(parents=True, exist_ok=True)

    bin_path = _require_emulator_bin('fsuae')

    model = _conf_value(conf, f'{ctx.system}.fsuae_model', '')
    if not model:
        model = _conf_value(conf, 'fsuae.model', '')
    model = _FSUAE_MODELS.get(model, 'A500')

    cmd = [
        str(bin_path),
        '--fullscreen',
        f'--amiga-model={model}',
        f'--base_dir={cfg_dir}',
        f'--kickstarts_dir={BIOS}',
        f'--save_states_dir={saves_dir}',
        '--zoom=auto',
    ]

    ext = rom.suffix.lower()
    if ext in ('.cue', '.iso', '.chd') or model in ('CD32', 'CDTV'):
        cmd.append(f'--cdrom_image_0={rom}')
    else:
        floppies = _fsuae_floppy_list(rom)
        for i, floppy in enumerate(floppies[:4]):
            cmd.append(f'--floppy_image_{i}={floppy}')
            cmd.append(f'--floppy_drive_{i}={floppy}')

    for ctrl in ctx.controllers[:4]:
        port_name = ctrl.name if ctrl.name else 'auto'
        cmd.append(f'--joystick_port_{ctrl.player - 1}={port_name}')

    env = _build_game_env(conf, ctx)
    return _run_game_command(ctx, cmd, env).returncode

register(Emulator('fsuae', launch_fsuae, binaries=('fs-uae', 'fsuae')))
