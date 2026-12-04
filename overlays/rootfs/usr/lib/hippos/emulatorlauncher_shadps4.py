from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from emulatorlauncher_shared import (
    _game_bool,
    _game_value,
    LaunchContext,
    _build_game_env,
    _display_resolution_from_conf,
    _find_executable,
    _load_effective_hippos_conf,
    _log,
    _read_toml,
    _run_game_command,
    _sync_tree,
    _require_emulator_bin,
)

from HipposPaths import CACHE, CONFIGS, HOME, SAVES, USERDATA
from emulatorlauncher_registry import Emulator, register

def _shared_sys_modules() -> Optional[Path]:
    for modules in (USERDATA / 'bios' / 'shadps4' / 'sys_modules',
                    USERDATA / 'bios' / 'ps4' / 'sys_modules',
                    USERDATA / 'bios' / 'sys_modules'):
        if modules.is_dir() and any(modules.iterdir()):
            return modules
    return None

def _read_shadps4_json(path: Path) -> dict[str, dict[str, object]]:
    try:
        config = json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        _log.warning("Could not read %s: %s", path, exc)
        return {}
    return config if isinstance(config, dict) else {}

def _share_desktop_patches(user_dir: Path) -> None:
    SHADPS4_PATCHES_DIR.mkdir(parents=True, exist_ok=True)
    patches = user_dir / 'patches'
    if patches.is_symlink():
        if patches.readlink() == SHADPS4_PATCHES_DIR:
            return
        patches.unlink()
    elif patches.is_dir():
        if any(patches.iterdir()):
            _log.warning("Keeping %s: move its patches to %s to share them with the desktop launcher",
                         patches, SHADPS4_PATCHES_DIR)
            return
        patches.rmdir()
    patches.symlink_to(SHADPS4_PATCHES_DIR)

def write_shadps4_config(ctx: LaunchContext) -> None:
    conf = _load_effective_hippos_conf()
    display_resolution = _display_resolution_from_conf(conf)
    SHADPS4_RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    if SHADPS4_BUNDLE_DIR.exists():
        _sync_tree(SHADPS4_BUNDLE_DIR, SHADPS4_RUNTIME_DIR)

    user_dir = SHADPS4_RUNTIME_DIR / 'user'
    if not user_dir.is_dir():
        user_dir = SHADPS4_RUNTIME_DIR / 'shadPS4'
    config_path = user_dir / 'config.json'
    config = _read_shadps4_json(config_path)

    general = config.setdefault('General', {})
    general['install_dirs'] = [{'path': str(SHADPS4_ROM_DIR), 'enabled': True}]
    general['addon_install_dir'] = str(SHADPS4_ROM_DIR / 'DLC')
    general['discord_rpc_enabled'] = False
    general['home_dir'] = str(SHADPS4_SAVES)
    if not general.get('sys_modules_dir'):
        legacy_modules = _read_toml(user_dir / 'config.toml').get('General', {}).get('sysModulesPath')
        modules = legacy_modules or _shared_sys_modules()
        if modules:
            general['sys_modules_dir'] = str(modules)
    lang_value = _game_value(conf, ctx, 'shadps4_console_lang', '')
    general['console_language'] = int(lang_value) if lang_value else 1

    gpu = config.setdefault('GPU', {})
    gpu.setdefault('patch_shaders', True)
    gpu['full_screen'] = True
    gpu['full_screen_mode'] = 'Fullscreen (Borderless)'
    if display_resolution is not None:
        gpu['window_width'], gpu['window_height'] = (int(v) for v in display_resolution)
    gpu['hdr_allowed'] = _game_bool(conf, ctx, 'shadps4_hdr', False)

    user_dir.mkdir(parents=True, exist_ok=True)
    _share_desktop_patches(user_dir)
    SHADPS4_SAVES.mkdir(parents=True, exist_ok=True)
    SHADPS4_ROM_DIR.mkdir(parents=True, exist_ok=True)
    config_path.write_text(json.dumps(config, indent=4) + '\n', encoding='utf-8')

SHADPS4_ADDON_SUFFIXES = ('-update', '-patch', '-mods', '-dlc')


def _game_eboot(game_dir: Path) -> Optional[Path]:
    if (game_dir / 'eboot.bin').exists():
        return game_dir / 'eboot.bin'
    for sub in sorted(game_dir.iterdir()):
        if sub.is_dir() and not sub.name.lower().endswith(SHADPS4_ADDON_SUFFIXES) and (sub / 'eboot.bin').exists():
            return sub / 'eboot.bin'
    return None


def launch_shadps4(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('shadps4')

    write_shadps4_config(ctx)
    for user_dir in ('savedata', 'trophy', 'inputs'):
        (SHADPS4_SAVES / '1000' / user_dir).mkdir(parents=True, exist_ok=True)
    runtime_exe = _find_executable(SHADPS4_RUNTIME_DIR) or bin_path
    if not runtime_exe.exists():
        return 1

    if ctx.rom.name == 'config':
        launch_target = None
    elif ctx.rom.suffix.lower() == '.ps4' and (ctx.rom.parent / 'eboot.bin').exists():
        launch_target = ctx.rom.parent / 'eboot.bin'
    elif ctx.rom.is_dir():
        launch_target = _game_eboot(ctx.rom) or ctx.rom
    else:
        launch_target = ctx.rom

    conf = _load_effective_hippos_conf()
    cmd = [str(runtime_exe)]
    if launch_target is not None:
        cmd.append(str(launch_target))

    env = _build_game_env(conf, ctx)
    env['SDL_JOYSTICK_HIDAPI'] = '0'
    env['HOME'] = str(HOME)
    env['XDG_CONFIG_HOME'] = str(SHADPS4_CONFIG_DIR)
    env['XDG_DATA_HOME'] = str(SHADPS4_RUNTIME_DIR)
    env['XDG_CACHE_HOME'] = str(CACHE / 'shadps4')
    result = _run_game_command(ctx, cmd, env, cwd=SHADPS4_RUNTIME_DIR)
    return result.returncode

SHADPS4_CONFIG_DIR = CONFIGS / 'shadps4'
SHADPS4_RUNTIME_DIR = CONFIGS / 'shadps4-runtime'
SHADPS4_SAVES = SAVES / 'shadps4'
SHADPS4_BUNDLE_DIR = Path('/opt/emulators/shadps4')
SHADPS4_ROM_DIR = USERDATA / 'roms' / 'ps4'
SHADPS4_PATCHES_DIR = USERDATA / 'shadPS4' / 'patches'

register(Emulator('shadps4', launch_shadps4))
