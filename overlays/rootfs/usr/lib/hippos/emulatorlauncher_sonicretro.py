from __future__ import annotations

from pathlib import Path

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _ensure_section,
    _load_hippos_conf,
    _new_ini_parser,
    _run_game_command,
    _require_emulator_bin,
)

from emulatorlauncher_registry import Emulator, register

def _write_ini(path: Path, values: dict[str, dict[str, str]]) -> None:
    parser = _new_ini_parser()
    parser.read(path, encoding='utf-8')
    for section, keys in values.items():
        _ensure_section(parser, section)
        parser[section].update(keys)
    with path.open('w', encoding='utf-8') as handle:
        parser.write(handle, space_around_delimiters=False)

def launch_sonicretro(ctx: LaunchContext) -> int:
    binary = _require_emulator_bin('soniccd' if ctx.rom.suffix.lower() == '.scd' else 'sonic2013')
    game_dir = ctx.rom if ctx.rom.is_dir() else ctx.rom.parent
    _write_ini(game_dir / 'settings.ini', {'Window': {'FullScreen': 'true'}})
    conf = _load_hippos_conf()
    env = _build_game_env(conf, ctx)
    return _run_game_command(ctx, [str(binary)], env, cwd=game_dir).returncode

register(Emulator('sonic2013', launch_sonicretro, writes_to_rom=True))
register(Emulator('soniccd', launch_sonicretro, writes_to_rom=True))
