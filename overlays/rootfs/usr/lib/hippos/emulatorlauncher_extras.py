from __future__ import annotations

from emulatorlauncher_shared import (
    _game_bool,
    _game_int,
    _game_value,
    LaunchContext,
    _build_game_env,
    _require_emulator_bin,
    _run_game_command,
    _load_effective_hippos_conf,
    _read_toml,
    _write_toml,
)

from HipposPaths import CONFIGS
from emulatorlauncher_xenia import XENIA_CACHE_DIR, XENIA_SAVES_DIR, _xenia_base_config
from emulatorlauncher_registry import Emulator, register

def launch_xenia_edge(ctx: LaunchContext) -> int:
    conf = _load_effective_hippos_conf()

    cfg_dir = CONFIGS / 'xenia-edge'
    cfg_dir.mkdir(parents=True, exist_ok=True)
    XENIA_SAVES_DIR.mkdir(parents=True, exist_ok=True)
    XENIA_CACHE_DIR.mkdir(parents=True, exist_ok=True)

    toml_file = cfg_dir / 'xenia-edge.config.toml'
    config = _read_toml(toml_file) or _xenia_base_config(None)

    gpu = config.setdefault('GPU', {})
    gpu['gpu'] = _game_value(conf, ctx, 'xenia_api', 'vulkan').lower()
    gpu['vsync'] = _game_bool(conf, ctx, 'xenia_vsync', True)
    gpu['framerate_limit'] = _game_int(conf, ctx, 'xenia_vsync_fps', 0)

    storage = config.setdefault('Storage', {})
    storage['cache_root']   = str(XENIA_CACHE_DIR)
    storage['content_root'] = str(XENIA_SAVES_DIR)
    storage['storage_root'] = str(cfg_dir)
    storage['mount_cache']  = True

    config.setdefault('Display', {})['fullscreen'] = True
    config.setdefault('HID', {})['hid'] = 'sdl'
    config.setdefault('General', {})['discord'] = False
    config.setdefault('Logging', {})['log_level'] = 1
    config.setdefault('Profiles', {})['default_profile_gamertag'] = 'Player'

    _write_toml(toml_file, config)

    bin_path = _require_emulator_bin('xenia-edge')

    rom = ctx.rom
    if rom.suffix == '.xbox360':
        try:
            first = rom.read_text(encoding='utf-8').splitlines()[0].strip().lstrip('/')
            candidate = rom.parent / first
            if candidate.exists():
                rom = candidate
        except Exception:
            pass

    cmd = [str(bin_path), f'--storage_root={cfg_dir}', str(rom)]

    env = _build_game_env(conf, ctx)
    env['SDL_JOYSTICK_HIDAPI'] = '0'
    env['VKD3D_SHADER_CACHE_PATH'] = str(XENIA_CACHE_DIR)

    return _run_game_command(ctx, cmd, env, cwd=cfg_dir).returncode

register(Emulator('xenia-edge', launch_xenia_edge))
