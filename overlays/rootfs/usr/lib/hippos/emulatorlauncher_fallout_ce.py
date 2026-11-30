from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _game_value,
    _load_effective_hippos_conf,
    _run_game_command,
    _require_emulator_bin,
)

from emulatorlauncher_sonic_mania import _link_into
from emulatorlauncher_sonicretro import _write_ini
from emulatorlauncher_registry import Emulator, register

FALLOUT_DEFAULT_RESOLUTION = (1280, 720)

@dataclass(frozen=True)
class FalloutGame:
    config_file: str
    resolution_file: str
    music_path: str
    data_files: dict[str, str]

FALLOUT_GAMES = {
    'fallout1-ce': FalloutGame('fallout.cfg', 'f1_res.ini', 'DATA/SOUND/MUSIC/', {
        'critter_dat': 'CRITTER.DAT', 'critter_patches': 'DATA',
        'master_dat': 'MASTER.DAT', 'master_patches': 'DATA',
    }),
    'fallout2-ce': FalloutGame('fallout2.cfg', 'f2_res.ini', 'sound/music/', {
        'critter_dat': 'critter.dat', 'critter_patches': 'data',
        'master_dat': 'master.dat', 'master_patches': 'data',
    }),
}

def _write_fallout_config(game_dir: Path, game: FalloutGame, ctx: LaunchContext, conf: dict[str, str]) -> None:
    _write_ini(game_dir / game.config_file, {
        'preferences': {
            'game_difficulty': _game_value(conf, ctx, 'fallout_game_difficulty', '1'),
            'combat_difficulty': _game_value(conf, ctx, 'fallout_combat_difficulty', '1'),
            'subtitles': _game_value(conf, ctx, 'fallout_subtitles', '0'),
        },
        'sound': {'music_path1': game.music_path, 'music_path2': game.music_path},
        'system': game.data_files,
    })
    width, height = ctx.resolution or FALLOUT_DEFAULT_RESOLUTION
    _write_ini(game_dir / game.resolution_file, {'MAIN': {
        'SCR_WIDTH': str(width),
        'SCR_HEIGHT': str(height),
        'SCALE_2X': '1' if width >= 1280 and height >= 960 else '0',
        'WINDOWED': '0',
    }})

def launch_fallout_ce(ctx: LaunchContext) -> int:
    binary = _require_emulator_bin(ctx.emulator)
    game_dir = ctx.rom if ctx.rom.is_dir() else ctx.rom.parent
    conf = _load_effective_hippos_conf()
    _write_fallout_config(game_dir, FALLOUT_GAMES[ctx.emulator], ctx, conf)
    link = _link_into(game_dir, binary)
    env = _build_game_env(conf, ctx)
    return _run_game_command(ctx, [str(link)], env, cwd=game_dir).returncode

register(Emulator('fallout1-ce', launch_fallout_ce, writes_to_rom=True))
register(Emulator('fallout2-ce', launch_fallout_ce, writes_to_rom=True))
