from __future__ import annotations
import os
from dataclasses import replace
from pathlib import Path
from typing import Optional

from emulatorlauncher_shared import (
    ControllerInfo,
    LaunchContext,
    NetplaySession,
    _build_game_env,
    _conf_bool,
    _conf_int,
    _conf_value,
    _game_setting,
    _load_es_input_configs,
    _load_effective_hippos_conf,
    _load_hippos_conf,
    _log,
    _pick_es_profile,
    _ra_analog_dpad_mode,
    _ra_binding_value,
    _ra_btn_map_for_ctx,
    _ra_type_suffix,
    _run_game_command,
    _dos_folder_program,
    _require_emulator_bin,
    EmulatorNotInstalled,
)

from libretro_cores import REPLACED_CORES, core_file_names

from HipposPaths import BIOS, CHEATS, CONFIGS, EMULATORS_ROOT, RETROARCH_ROOT, SAVES, SCREENSHOTS, USERDATA, USER_DECORATIONS, USER_SHADERS
from emulatorlauncher_registry import Emulator, lookup, register

def launch_libretro(ctx: LaunchContext) -> int:
    if not RETROARCH_BIN.is_file():
        raise EmulatorNotInstalled('retroarch')
    if not ctx.core:
        _log.error("No core configured for system '%s'", ctx.system)
        return 1

    core_path = find_core(ctx.core)
    if core_path is None:
        _log.error(
            "Core '%s_libretro.so' not found. Searched:\n  %s",
            ctx.core,
            '\n  '.join(str(p) for p in _core_search_paths()),
        )
        return 1
    replacement = REPLACED_CORES.get(ctx.core)
    if replacement and core_path.name == f'{replacement}_libretro.so':
        ctx = replace(ctx, core=replacement)

    conf = _load_hippos_conf()
    _write_retroarch_core_options(ctx, conf)
    ra_cfg = _write_retroarch_config(ctx.controllers, ctx, core_dir=core_path.parent)
    ra_game_cfg = _write_retroarch_game_overrides(ctx)
    (SAVES / ctx.system).mkdir(parents=True, exist_ok=True)

    cmd = [
        str(RETROARCH_BIN),
        '--verbose',
        '--log-file', str(USERDATA / 'system' / 'logs' / 'retroarch.log'),
        '-L', str(core_path),
        '--config', str(ra_cfg),
        *_retroarch_netplay_args(ctx.netplay),
    ]
    if ra_game_cfg is not None:
        cmd += ['--appendconfig', str(ra_game_cfg)]
    if ctx.rom.suffix != LAUNCH_FILE_SUFFIX:
        program = _dos_folder_program(ctx.rom) if ctx.core.startswith('dosbox') and ctx.rom.is_dir() else None
        cmd.append(str(program or ctx.rom))
    _log.info("Launching: %s", ' '.join(cmd))

    env = _build_game_env(conf, ctx)
    try:
        result = _run_game_command(ctx, cmd, env)
    finally:
        if ra_game_cfg is not None:
            ra_game_cfg.unlink(missing_ok=True)
    return result.returncode

def launch_standalone(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin(ctx.emulator)

    (SAVES / ctx.system).mkdir(parents=True, exist_ok=True)

    conf = _load_hippos_conf()
    emulator = lookup(ctx.emulator)
    fullscreen_flags = list(emulator.fullscreen_flags) if emulator else []
    cmd = [str(bin_path)] + fullscreen_flags + [str(ctx.rom)]
    _log.info("Launching standalone: %s", ' '.join(cmd))

    env = _build_game_env(conf, ctx)
    result = _run_game_command(ctx, cmd, env)
    return result.returncode

RA_CONFIG_DIR = CONFIGS / 'retroarch'
RA_CUSTOM_CFG = RA_CONFIG_DIR / 'retroarchcustom.cfg'
RA_CORES_CFG  = RA_CONFIG_DIR / 'cores' / 'retroarch-core-options.cfg'

RETROARCH_BIN = RETROARCH_ROOT / 'bin' / 'retroarch'

LIBRETRO_RATIO_INDEXES: tuple[str, ...] = (
    '4/3', '16/9', '16/10', '16/15', '21/9', '1/1', '2/1', '3/2', '3/4',
    '4/1', '9/16', '5/4', '6/5', '7/9', '8/3', '8/7', '19/12', '19/14',
    '30/17', '32/9', 'config', 'squarepixel', 'core', 'custom', 'full',
)

LAUNCH_FILE_SUFFIX = '.libretro'

CORE_SEARCH_PATHS = [
    RETROARCH_ROOT / 'cores',
    Path('/usr/lib/x86_64-linux-gnu/libretro'),
    Path('/usr/lib/aarch64-linux-gnu/libretro'),
    Path('/usr/lib/libretro'),
]

def _ratio_index(conf: dict[str, str]) -> int:
    ratio = _conf_value(conf, 'global.ratio', 'core')
    if ratio in LIBRETRO_RATIO_INDEXES:
        return LIBRETRO_RATIO_INDEXES.index(ratio)
    return LIBRETRO_RATIO_INDEXES.index('core')

def _core_search_paths() -> list[Path]:
    paths = list(CORE_SEARCH_PATHS[:1])
    paths.extend(
        path
        for path in sorted(EMULATORS_ROOT.glob('*/cores'))
        if path not in paths
    )
    paths.extend(CORE_SEARCH_PATHS[1:])
    return paths

def find_core(core_name: str) -> Optional[Path]:
    filenames = core_file_names(core_name)
    for filename in filenames:
        for search_dir in _core_search_paths():
            candidate = search_dir / filename
            if candidate.exists():
                if filename != filenames[0]:
                    _log.info("Resolved libretro core alias %s -> %s", core_name, filename)
                return candidate
    return None

_CORE_P1_DEVICE: dict[str, str] = {
    'atari800': '513', 'cap32': '513', '81': '259', 'fuse': '769',
    'mupen64plus_next': '1',
    'beetle_pce': '769', 'beetle_pce_fast': '769',
    'genesisplusgx': '513', 'picodrive': '513',
    'genesis_plus_gx': '513',
    'prosystem': '1',
}
_CORE_P2_DEVICE: dict[str, str] = {
    'atari800': '513', 'fuse': '513',
    'genesisplusgx': '513', 'picodrive': '513',
    'genesis_plus_gx': '513',
}

_SYSTEM_P1_DEVICE: dict[str, str] = {
    'msx': '1', 'msx1': '1', 'msx2': '1', 'msx2+': '1', 'msxturbor': '1',
    'colecovision': '1',
}
_SYSTEM_P2_DEVICE: dict[str, str] = {
    'msx': '1', 'msx1': '1', 'msx2': '1', 'msx2+': '1', 'msxturbor': '1',
    'colecovision': '1',
}

_COMPLEX_DEVICE_SYSTEMS: frozenset[str] = frozenset({
    'snes', 'nes', 'psx', 'megadrive', 'mastersystem', 'saturn', 'pce',
    'pcenginecd', 'supergrafx', 'wii', 'gamecube',
})

def _set_libretro_device_types(
    cfg: _KVConfig,
    ctx: LaunchContext,
    conf: dict[str, str],
) -> None:
    core    = ctx.core
    system  = ctx.system
    nplayers = max((c.player for c in ctx.controllers), default=2)

    for i in range(1, nplayers + 1):
        cfg.set(f'input_libretro_device_p{i}', '"1"')

    if system in _COMPLEX_DEVICE_SYSTEMS:
        _set_complex_device_types(cfg, ctx, conf, nplayers)
        return

    if core in _CORE_P1_DEVICE:
        cfg.set('input_libretro_device_p1', f'"{_CORE_P1_DEVICE[core]}"')
    elif system in _SYSTEM_P1_DEVICE:
        cfg.set('input_libretro_device_p1', f'"{_SYSTEM_P1_DEVICE[system]}"')

    if core in _CORE_P2_DEVICE:
        cfg.set('input_libretro_device_p2', f'"{_CORE_P2_DEVICE[core]}"')
    elif system in _SYSTEM_P2_DEVICE:
        cfg.set('input_libretro_device_p2', f'"{_SYSTEM_P2_DEVICE[system]}"')

def _set_complex_device_types(
    cfg: _KVConfig,
    ctx: LaunchContext,
    conf: dict[str, str],
    nplayers: int,
) -> None:
    system = ctx.system
    core   = ctx.core

    if system == 'snes':
        p1 = conf.get(f'controller1_{core}') or conf.get('controller1_snes9x', '1')
        p2 = conf.get(f'controller2_{core}') or conf.get('controller2_snes9x', '257')
        cfg.set('input_libretro_device_p1', f'"{p1}"')
        cfg.set('input_libretro_device_p2', f'"{p2}"')
        cfg.set('input_libretro_device_p3', f'"{conf.get("controller3_snes9x", "1")}"')

    elif system == 'nes':
        cfg.set('input_libretro_device_p1', f'"{conf.get("controller1_nes", "1")}"')
        cfg.set('input_libretro_device_p2', f'"{conf.get("controller2_nes", "1")}"')

    elif system == 'psx':
        for ctrl in ctx.controllers:
            val = conf.get(f'controller{ctrl.player}_psx', '517')
            cfg.set(f'input_libretro_device_p{ctrl.player}', f'"{val}"')

    elif system in ('megadrive',):
        cfg.set('input_libretro_device_p1', f'"{conf.get("controller1_md", "513")}"')
        cfg.set('input_libretro_device_p2', f'"{conf.get("controller2_md", "513")}"')

    elif system == 'mastersystem':
        cfg.set('input_libretro_device_p1', f'"{conf.get("controller1_ms", "769")}"')
        cfg.set('input_libretro_device_p2', f'"{conf.get("controller2_ms", "769")}"')

    elif system == 'saturn':
        cfg.set('input_libretro_device_p1', f'"{conf.get("controller1_saturn", "1")}"')
        cfg.set('input_libretro_device_p2', f'"{conf.get("controller2_saturn", "1")}"')

    elif system in ('pce', 'pcenginecd', 'supergrafx'):
        cfg.set('input_libretro_device_p1', f'"{conf.get("controller1_pce", "1")}"')

    elif system in ('wii', 'gamecube'):
        cfg.set('input_libretro_device_p1', f'"{conf.get("controller1_wii", "1")}"')

def _retroarch_netplay_args(netplay: NetplaySession) -> list[str]:
    if not netplay.active:
        return []
    args = ['--host'] if netplay.mode == 'host' else ['--connect', netplay.host]
    args += ['--port', netplay.port]
    if netplay.session:
        args += ['--mitm-session', netplay.session]
    if netplay.nickname:
        args += ['--nick', netplay.nickname]
    return args

def _write_retroarch_netplay(cfg: _KVConfig, netplay: NetplaySession, conf: dict[str, str]) -> None:
    if not netplay.active:
        return
    is_host = netplay.mode == 'host'
    cfg.set('netplay_ip_port',             f'"{netplay.port}"')
    cfg.set('netplay_nickname',            f'"{netplay.nickname}"')
    cfg.set('netplay_start_as_spectator',  '"true"' if netplay.mode == 'spectator' else '"false"')
    cfg.set('cheevos_hardcore_mode_enable', '"false"')
    if is_host:
        cfg.set('netplay_password',          f'"{_conf_value(conf, "global.netplay.password")}"')
        cfg.set('netplay_spectate_password', f'"{_conf_value(conf, "global.netplay.spectatepassword")}"')
        cfg.set('netplay_public_announce',   '"true"' if _conf_bool(conf, 'global.netplay_public_announce') else '"false"')
    else:
        cfg.set('netplay_ip_address', f'"{netplay.host}"')

    relay = _conf_value(conf, 'global.netplay.relay')
    use_relay = is_host and relay not in ('', 'none')
    cfg.set('netplay_use_mitm_server', '"true"' if use_relay else '"false"')
    if use_relay:
        cfg.set('netplay_mitm_server', f'"{relay}"')
        if relay == 'custom':
            cfg.set('netplay_custom_mitm_server', f'"{_conf_value(conf, "global.netplay.customserver")}"')
    _log.info("netplay: mode=%s host=%s port=%s session=%s relay=%s", netplay.mode, netplay.host,
              netplay.port, netplay.session, relay if use_relay else 'none')

_REMAPS_DIR = RA_CONFIG_DIR / 'remaps'

def _write_retroarch_remapping(cfg: _KVConfig, ctx: LaunchContext) -> None:
    remap_dir = _REMAPS_DIR / ctx.system
    remap_file = remap_dir / f'{ctx.system}.rmp'
    if not remap_file.exists():
        return
    cfg.set('input_remapping_directory', f'"{remap_dir}"')
    cfg.set('input_remapping_path',      f'"{remap_file}"')
    _log.info("remapping: using %s", remap_file)

_SYSTEMS_NO_REWIND: frozenset[str] = frozenset({
    'sega32x', 'psx', 'zxspectrum', 'n64', 'n64dd',
    'dreamcast', 'atomiswave', 'naomi', 'naomi2', 'saturn',
})

_SYSTEMS_NO_RUNAHEAD: frozenset[str] = frozenset({
    'sega32x', 'n64', 'n64dd', 'dreamcast', 'atomiswave',
    'naomi', 'naomi2', 'saturn',
})

_CORES_FORCE_SLANG: frozenset[str] = frozenset({'mupen64plus_next'})

_RA_DPAD_MAP: list[tuple[str, str]] = [
    ('up',    'up'),
    ('down',  'down'),
    ('left',  'left'),
    ('right', 'right'),
]

_RA_AXIS_MAP: list[tuple[str, str]] = [
    ('joystick1left', 'l_x'),
    ('joystick1up',   'l_y'),
    ('joystick2left', 'r_x'),
    ('joystick2up',   'r_y'),
]

_RA_GUN_BTN_MAP: dict[str, str] = {
    'a':        'aux_a',
    'b':        'aux_b',
    'y':        'aux_c',
    'pageup':   'offscreen_shot',
    'pagedown': 'trigger',
    'start':    'start',
    'select':   'select',
}

def _write_retroarch_controller_bindings(
    cfg: '_KVConfig',
    controllers: list['ControllerInfo'],
    profiles: 'ESProfiles',
    ctx: Optional['LaunchContext'] = None,
) -> None:
    system   = ctx.system if ctx else ''
    core     = ctx.core   if ctx else ''
    lightgun = ctx.lightgun if ctx else False
    altlayout = ''
    if ctx:
        conf = _load_hippos_conf()
        altlayout = _conf_value(conf, f'{system}.altlayout', _conf_value(conf, 'global.altlayout', ''))

    for ctrl in controllers:
        n = ctrl.player
        profile = _pick_es_profile(profiles, ctrl)
        if profile is None:
            continue

        btn_map = _ra_btn_map_for_ctx(profile, system, core, altlayout)

        for es_name, ra_name in btn_map.items():
            binding = profile.inputs.get(es_name)
            if binding is None:
                continue
            suffix = _ra_type_suffix(binding)
            cfg.set(f'input_player{n}_{ra_name}_{suffix}', f'"{_ra_binding_value(binding)}"')

        for es_name, ra_name in _RA_DPAD_MAP:
            binding = profile.inputs.get(es_name)
            if binding is None:
                continue
            suffix = _ra_type_suffix(binding)
            val = f'"{_ra_binding_value(binding)}"'
            cfg.set(f'input_player{n}_{ra_name}_{suffix}', val)
            if lightgun:
                cfg.set(f'input_player{n}_gun_dpad_{ra_name}_{suffix}', val)

        if lightgun:
            for es_name, gun_name in _RA_GUN_BTN_MAP.items():
                binding = profile.inputs.get(es_name)
                if binding is None:
                    continue
                suffix = _ra_type_suffix(binding)
                cfg.set(f'input_player{n}_gun_{gun_name}_{suffix}', f'"{_ra_binding_value(binding)}"')

        for es_name, ra_base in _RA_AXIS_MAP:
            binding = profile.inputs.get(es_name)
            if binding is None:
                continue
            if binding.type != 'axis':
                continue
            primary_sign  = '-' if binding.value < 0 else '+'
            opposite_sign = '+' if primary_sign == '-' else '-'
            cfg.set(f'input_player{n}_{ra_base}_minus_axis', f'"{primary_sign}{binding.code}"')
            cfg.set(f'input_player{n}_{ra_base}_plus_axis',  f'"{opposite_sign}{binding.code}"')

        cfg.set(f'input_player{n}_analog_dpad_mode', f'"{_ra_analog_dpad_mode(profile, system)}"')

class _KVConfig:

    def __init__(self, path: Path, separator: str = ' ') -> None:
        self.path = path
        self.sep = separator
        self._data: dict[str, str] = {}
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        for line in self.path.read_text(encoding='latin1').splitlines():
            key, separator, value = line.partition('=')
            key = key.strip()
            if separator and key and not key.startswith(('#', ';')):
                self._data[key] = value.strip()

    def set(self, key: str, value: str) -> None:
        self._data[key] = value

    def unset(self, key: str) -> None:
        self._data.pop(key, None)

    def clear_prefix(self, prefix: str) -> None:
        for k in [k for k in self._data if k.startswith(prefix)]:
            del self._data[k]

    def write(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open('w') as fh:
            for key, value in self._data.items():
                fh.write(f'{key}{self.sep}={self.sep}{value}\n')

def _set_menu_driver(cfg: _KVConfig, conf: dict[str, str]) -> None:
    menu_driver = _conf_value(conf, 'global.retroarch.menu_driver')
    if menu_driver:
        cfg.set('menu_driver', f'"{menu_driver}"')
    else:
        cfg.unset('menu_driver')

def _write_retroarch_config(controllers: list[ControllerInfo], ctx: Optional[LaunchContext] = None, *, core_dir: Path) -> Path:
    conf = _load_hippos_conf()
    cfg = _KVConfig(RA_CUSTOM_CFG, separator=' ')

    system_saves = SAVES / ctx.system if ctx is not None else SAVES
    cfg.set('savefile_directory',       f'"{system_saves}"')
    cfg.set('savestate_directory',      f'"{system_saves}"')
    cfg.set('sort_savefiles_enable',    '"false"')
    cfg.set('sort_savestates_enable',   '"false"')
    cfg.set('screenshot_directory',     f'"{SCREENSHOTS}"')
    cfg.set('system_directory',         f'"{BIOS}"')
    cfg.set('core_options_path',        f'"{RA_CORES_CFG}"')
    cfg.set('global_core_options',      '"true"')
    cfg.set('assets_directory',         '"/usr/share/libretro/assets"')
    cfg.set('libretro_directory',       f'"{core_dir}"')
    cfg.set('libretro_info_path',       f'"{RETROARCH_ROOT / 'info'}"')
    cfg.set('core_info_cache_enable',   '"false"')
    cfg.set('audio_filter_dir',         f'"{RETROARCH_ROOT / 'filters' / 'audio'}"')
    cfg.set('video_filter_dir',         f'"{RETROARCH_ROOT / 'filters' / 'video'}"')
    cfg.set('video_shader_dir',         f'"{USER_SHADERS}"')
    cfg.set('cheat_database_path',      f'"{CHEATS}"')
    cfg.set('overlay_directory',        f'"{USER_DECORATIONS}"')

    cfg.set('video_fullscreen',         '"true"')
    cfg.set('video_threaded',           '"true"' if _conf_bool(conf, 'global.video_threaded') else '"false"')
    cfg.set('video_gpu_screenshot',     '"true"')
    cfg.set('aspect_ratio_index',       f'"{_ratio_index(conf)}"')

    cfg.set('video_smooth',             '"true"' if _conf_bool(conf, 'global.smooth') else '"false"')

    cfg.set('video_scale_integer',      '"true"' if _conf_bool(conf, 'global.integerscale') else '"false"')

    system = ctx.system if ctx is not None else ''
    rewind_ok = system not in _SYSTEMS_NO_REWIND
    cfg.set('rewind_enable', '"true"' if (_conf_bool(conf, 'global.rewind') and rewind_ok) else '"false"')

    runahead = _conf_int(conf, 'global.runahead', 0)
    runahead_ok = system not in _SYSTEMS_NO_RUNAHEAD
    cfg.set('run_ahead_enabled', '"false"')
    cfg.set('preemptive_frames_enable', '"false"')
    cfg.set('run_ahead_frames', '"0"')
    cfg.set('run_ahead_secondary_instance', '"false"')
    if runahead > 0 and runahead_ok:
        if _conf_bool(conf, 'global.preemptiveframes'):
            cfg.set('preemptive_frames_enable', '"true"')
        else:
            cfg.set('run_ahead_enabled', '"true"')
        cfg.set('run_ahead_frames', f'"{runahead}"')
        if _conf_bool(conf, 'global.secondinstance'):
            cfg.set('run_ahead_secondary_instance', '"true"')

    cfg.set('video_frame_delay_auto',   '"true"' if _conf_bool(conf, 'global.video_frame_delay_auto') else '"false"')
    cfg.set('vrr_runloop_enable',       '"true"' if _conf_bool(conf, 'global.vrr_runloop_enable') else '"false"')

    shaderset = conf.get('global.shaderset', 'none').strip()
    core = ctx.core if ctx is not None else ''
    shader_ext = 'slang' if core in _CORES_FORCE_SLANG else 'glslp'
    bezel_path = ctx.bezel if ctx is not None else None
    if bezel_path is not None:
        from hippos_bezels import SHADER_BEZEL, SHADER_BEZEL_DIR
        cfg.set('video_shader_enable', '"true"')
        cfg.set('video_shader_dir',    f'"{SHADER_BEZEL_DIR}"')
        cfg.set('video_shader',        f'"{SHADER_BEZEL}"')
    elif shaderset and shaderset != 'none':
        cfg.set('video_shader_enable', '"true"')
        cfg.set('video_shader', f'"{USER_SHADERS}/{shaderset}.{shader_ext}"')
    else:
        cfg.set('video_shader_enable', '"false"')

    _set_menu_driver(cfg, _load_effective_hippos_conf())

    if Path('/etc/switchres.ini').exists():
        cfg.set('crt_switch_resolution',          '"4"')
        cfg.set('crt_switch_resolution_super',    '"0"')
        cfg.set('menu_driver',                    '"rgui"')
        cfg.set('menu_enable_widgets',            '"false"')
        cfg.set('notification_show_refresh_rate', '"false"')
        cfg.set('video_font_size',                '"10"')

    cfg.set('input_autodetect_enable',  '"false"')
    cfg.set('input_joypad_driver',      '"udev"')
    cfg.set('input_enable_hotkey',      '"shift"')
    cfg.set('input_exit_emulator',      '"escape"')
    cfg.set('quit_press_twice',         '"false"')
    cfg.set('gamemode_enable',          '"false"')
    cfg.set('input_menu_toggle',        '"f1"')
    cfg.set('input_pause_toggle',       '"p"')
    cfg.set('input_save_state',         '"f3"')
    cfg.set('input_load_state',         '"f4"')
    cfg.set('input_screenshot',         '"nul"')
    _profiles = _load_es_input_configs()

    p1 = next((c for c in controllers if c.player == 1), None)
    if p1:
        _profile = _pick_es_profile(_profiles, p1)
        if _profile:
            _hk = _profile.inputs.get('hotkey')
            if _hk and _hk.type == 'button':
                cfg.set('input_enable_hotkey_btn', f'"{_hk.code}"')

    cfg.clear_prefix('input_player')

    for ctrl in controllers:
        cfg.set(f'input_player{ctrl.player}_joypad_index', f'"{ctrl.index}"')

    _write_retroarch_controller_bindings(cfg, controllers, _profiles, ctx)

    if ctx is not None:
        _set_libretro_device_types(cfg, ctx, conf)
        _write_retroarch_remapping(cfg, ctx)

    cfg.set('notification_show_remap_load', '"false"')
    cfg.set('rgui_show_start_screen',   '"false"')
    cfg.set('content_show_favorites',   '"false"')
    cfg.set('content_show_images',      '"false"')
    cfg.set('content_show_music',       '"false"')
    cfg.set('content_show_video',       '"false"')
    cfg.set('content_show_history',     '"false"')
    cfg.set('content_show_playlists',   '"false"')
    cfg.set('menu_show_load_core',      '"false"')
    cfg.set('menu_show_online_updater', '"false"')
    cfg.set('menu_show_core_updater',   '"false"')

    cfg.set('config_save_on_exit',      '"false"')
    cfg.set('log_to_file',              '"true"')
    cfg.set('log_dir',                  f'"{USERDATA / "system" / "logs"}"')
    cfg.set('log_to_file_timestamp',    '"false"')
    cfg.set('savestate_auto_save',      '"true"' if _conf_bool(conf, 'global.autosave') else '"false"')
    cfg.set('savestate_auto_load',      '"true"' if _conf_bool(conf, 'global.autosave') else '"false"')

    cheevos = _conf_bool(conf, 'global.retroachievements')
    cfg.set('cheevos_enable', '"true"' if cheevos else '"false"')
    if cheevos:
        username = conf.get('global.retroachievements.username', '')
        password = conf.get('global.retroachievements.password', '')
        hardcore = _conf_bool(conf, 'global.retroachievements.hardcore')
        if username:
            cfg.set('cheevos_username', f'"{username}"')
        if password:
            cfg.set('cheevos_password', f'"{password}"')
        cfg.set('cheevos_hardcore_mode_enable', '"true"' if hardcore else '"false"')

    cfg.set('input_rumble_gain', f'"{_conf_value(conf, "global.rumble_gain", "")}"')

    audio_vol = _conf_value(conf, 'global.audio_volume', '0')
    cfg.set('audio_volume', f'"{audio_vol}"')

    ai_enabled = _conf_bool(conf, 'global.ai_service_enabled')
    cfg.set('ai_service_enable', '"true"' if ai_enabled else '"false"')
    if ai_enabled:
        chosen_lang = _conf_value(conf, 'global.ai_target_lang', 'En')
        chosen_url = _conf_value(conf, 'global.ai_service_url', 'http://ztranslate.net/service?api_key=BATOCERA')
        cfg.set('ai_service_mode', '"0"')
        cfg.set('ai_service_source_lang', '"0"')
        cfg.set('ai_service_url', f'"{chosen_url}&mode=Fast&output=png&target_lang={chosen_lang}"')
        cfg.set('ai_service_pause', '"true"' if _conf_bool(conf, 'global.ai_service_pause') else '"false"')

    if ctx is not None:
        _write_retroarch_netplay(cfg, ctx.netplay, conf)

    cfg.write()
    _log.info("Wrote retroarch config: %s", RA_CUSTOM_CFG)
    return RA_CUSTOM_CFG

ODIN_SHARED_SETS: tuple[str, ...] = ('hikaru', 'mie', 'jvs13551', '18wheelr', 'srally2')

def _link_odin_shared_sets() -> None:
    odin_dir = BIOS / 'odin'
    odin_dir.mkdir(parents=True, exist_ok=True)
    for name in ODIN_SHARED_SETS:
        target = odin_dir / f'{name}.zip'
        if (BIOS / f'{name}.zip').is_file() and not target.is_symlink() and not target.exists():
            target.symlink_to(Path('..') / f'{name}.zip')

def _write_retroarch_core_options(ctx: LaunchContext, conf: dict[str, str]) -> None:
    RA_CORES_CFG.parent.mkdir(parents=True, exist_ok=True)
    opts: dict[str, str] = {}

    def _get(key: str, default: str = '') -> str:
        return conf.get(f'{ctx.system}.{key}') or conf.get(f'global.{key}', default)

    core = ctx.core

    if core in ('stella', 'stella2014'):
        opts['stella_console']             = _get('stella_console', 'auto')
        opts['stella_palette']             = _get('stella_palette', 'standard')
        opts['stella_filter']              = _get('stella_filter', 'disabled')
        opts['stella_crop_hoverscan']      = _get('stella_crop_hoverscan', 'disabled')
        opts['stella_ntsc_aspect']         = _get('stella_ntsc_aspect', 'par')
        opts['stella_phosphor']            = _get('stella_phosphor', 'auto')
        opts['stella_phosphor_blend']      = _get('stella_phosphor_blend', '60')

    elif core in ('snes9x', 'snes9x_next'):
        opts['snes9x_gfx_hires']          = _get('snes9x_gfx_hires', 'enabled')
        opts['snes9x_overscan']            = _get('snes9x_overscan', 'enabled')
        opts['snes9x_aspect']              = _get('snes9x_aspect', '4:3')
        opts['snes9x_region']              = _get('snes9x_region', 'auto')

    elif core in ('mgba',):
        opts['mgba_gb_model']             = _get('mgba_gb_model', 'Autodetect')
        opts['mgba_sgb_borders']          = _get('mgba_sgb_borders', 'ON')
        opts['mgba_frameskip']            = _get('mgba_frameskip', '0')
        opts['mgba_color_correction']     = _get('mgba_color_correction', 'OFF')

    elif core in ('gambatte',):
        opts['gambatte_gb_colorization']  = _get('gambatte_gb_colorization', 'disabled')
        opts['gambatte_gb_internal_palette'] = _get('gambatte_gb_internal_palette', 'GB - DMG')
        opts['gambatte_mix_frames']       = _get('gambatte_mix_frames', 'disabled')

    elif core in ('genesisplusgx', 'genesis_plus_gx', 'genesis_plus_gx_wide'):
        opts['genesis_plus_gx_system_hw'] = _get('genesis_plus_gx_system_hw', 'auto')
        opts['genesis_plus_gx_region_detect'] = _get('genesis_plus_gx_region_detect', 'auto')
        opts['genesis_plus_gx_aspect_ratio']  = _get('genesis_plus_gx_aspect_ratio', 'auto')
        opts['genesis_plus_gx_render']        = _get('genesis_plus_gx_render', 'single field')

    elif core in ('fceumm',):
        opts['fceumm_region']             = _get('fceumm_region', 'Auto')
        opts['fceumm_overscan']           = _get('fceumm_overscan', 'enabled')
        opts['fceumm_palette']            = _get('fceumm_palette', 'default')

    elif core in ('beetle_pce', 'beetle_pce_fast'):
        opts['pce_cdimagedir']            = ''
        opts['pce_nospritelimit']         = _get('pce_nospritelimit', 'disabled')
        opts['pce_ocmultiplier']          = _get('pce_ocmultiplier', '1')
        opts['pce_aspect_ratio']          = _get('pce_aspect_ratio', 'auto')

    elif core == 'odin':
        _link_odin_shared_sets()

    elif core in ('mame', 'mame2003_plus'):
        opts['mame_read_config']          = _get('mame_read_config', 'disabled')
        opts['mame_write_config']         = _get('mame_write_config', 'disabled')
        opts['mame_boot_to_bios']         = _get('mame_boot_to_bios', 'disabled')
        opts['mame_softlists_enable']     = _get('mame_softlists_enable', 'enabled')
        opts['mame_softlists_auto_media'] = _get('mame_softlists_auto_media', 'enabled')
        opts['mame_media_type']           = _get('mame_media_type', 'rom')

    elif core == 'dosbox_pure' and ctx.system == 'win98':
        import hippos_dosbox_pure_ddrive
        import hippos_win9x
        opts['dosbox_pure_bootos_ramdisk'] = _game_setting(conf, ctx.system, ctx.rom, 'dosbox_pure_bootos_ramdisk') or 'diff'
        free_space = _game_setting(conf, ctx.system, ctx.rom, 'dosbox_pure_bootos_dfreespace')
        if free_space in ('', 'auto'):
            free_space = hippos_dosbox_pure_ddrive.free_space_for(ctx.rom, hippos_win9x.DOSBOX_PURE_SAVES)
        opts['dosbox_pure_bootos_dfreespace'] = free_space
        hippos_win9x.preset_dosbox_pure_autoboot(ctx.rom)

    elif core == 'fbneo':
        opts['fbneo-lightgun-hide-crosshair'] = _get('fbneo_hide_crosshair', 'enabled')
        opts['fbneo-allow-patched-romsets']   = _get('fbneo_patched_roms', 'enabled')

    elif core in ('atari800', 'a5200'):
        if ctx.system == 'atari800':
            opts['atari800_system']       = _get('atari800_system', '800XL (64K)')
            opts['atari800_ntscpal']      = _get('atari800_ntscpal', 'NTSC')
            opts['atari800_sioaccel']     = _get('atari800_sioaccel', 'enabled')
        else:
            opts['atari800_system']       = '5200'
            opts['atari800_CartType']     = 'enabled'

    elif core == 'mupen64plus_next':
        opts['mupen64plus-rdp-plugin']    = _get('mupen64plus_rdp', 'gliden64')
        opts['mupen64plus-rsp-plugin']    = _get('mupen64plus_rsp', 'hle')
        opts['mupen64plus-43screensize']  = _get('mupen64plus_screensize', '640x480')
        opts['mupen64plus-169screensize'] = _get('mupen64plus_169screensize', '854x480')

    if not opts:
        return

    existing: dict[str, str] = {}
    for options_file in (*sorted((RA_CONFIG_DIR / 'config').glob('*/*.opt')), RA_CORES_CFG):
        try:
            for line in options_file.read_text().splitlines():
                line = line.strip()
                if '=' in line and not line.startswith('#'):
                    k, _, v = line.partition('=')
                    existing[k.strip()] = v.strip().strip('"')
        except OSError:
            pass

    existing.update(opts)

    lines = [f'{k} = "{v}"' for k, v in sorted(existing.items())]
    RA_CORES_CFG.write_text('\n'.join(lines) + '\n')
    _log.info("core options: wrote %d entries for core '%s'", len(opts), core)

RETROARCH_MOUSE_PLAYERS = 4

def _write_retroarch_game_overrides(ctx: LaunchContext) -> Optional[Path]:
    if not (ctx.lightgun or ctx.wheel or ctx.trackball or ctx.spinner):
        return None

    cfg = _KVConfig(Path(f'/tmp/hippos-retroarch-{os.getpid()}-override.cfg'), separator=' ')

    if ctx.lightgun:
        for ctrl in ctx.controllers:
            cfg.set(f'input_player{ctrl.player}_mouse_index', '"0"')
        if ctx.core == 'nestopia':
            cfg.set('nestopia_zapper_device', '"lightgun"')
        elif ctx.core == 'fceumm':
            cfg.set('fceumm_zapper_mode', '"lightgun"')
        elif ctx.core == 'mame2003_plus':
            cfg.set('mame2003-plus_xy_device', '"lightgun"')
        elif ctx.core == 'genesis_plus_gx':
            cfg.set('genesis_plus_gx_gun_input', '"lightgun"')
        elif ctx.core == 'stella':
            cfg.set('stella_lightgun_crosshair', '"enabled"')
        elif ctx.core == 'reicast':
            cfg.set('reicast_lightgun1_crosshair', '"Red"')
            cfg.set('reicast_lightgun2_crosshair', '"Blue"')
            cfg.set('reicast_lightgun3_crosshair', '"Green"')
            cfg.set('reicast_lightgun4_crosshair', '"White"')
        elif ctx.core == 'fbneo':
            cfg.set('fbneo-lightgun-crosshair-emulation', '"always show"')
        elif ctx.core == 'bsnes':
            cfg.set('bsnes_touchscreen_lightgun_superscope_reverse', '"OFF"')

    if ctx.wheel:
        if ctx.core in ('mupen64plus', 'mupen64plus_next'):
            cfg.set('mupen64plus-astick-deadzone', '"0"')
            cfg.set('parallel-n64-astick-deadzone', '"0"')
        if ctx.core == 'reicast':
            cfg.set('reicast_analog_stick_deadzone', '"0%"')
        if ctx.core == 'beetle-saturn':
            cfg.set('beetle_saturn_analog_stick_deadzone', '"0%"')

    for control_type, enabled in (('trackball', ctx.trackball), ('spinner', ctx.spinner)):
        if not enabled:
            continue
        import hippos_trackballs_spinners
        indexes = hippos_trackballs_spinners.mouse_indexes(control_type)
        if indexes:
            for player in range(1, RETROARCH_MOUSE_PLAYERS + 1):
                index = indexes[player - 1] if player <= len(indexes) else -1
                cfg.set(f'input_player{player}_mouse_index', f'"{index}"')
            _log.info("%s mouse indexes: %s", control_type, indexes)

    cfg.write()
    _log.info("Wrote retroarch overrides: %s", cfg.path)
    return cfg.path

register(Emulator('libretro', launch_libretro, hotkeys='retroarch', netplay_upnp=False))
register(Emulator('retroarch', launch_libretro, netplay_upnp=False))
register(Emulator('abuse', launch_standalone))
register(Emulator('bstone', launch_standalone))
register(Emulator('cannonball', launch_standalone))
register(Emulator('cdogs', launch_standalone, fullscreen_flags=('--fullscreen',)))
register(Emulator('devilutionx', launch_standalone, fullscreen_flags=('--fullscreen',)))
register(Emulator('dhewm3', launch_standalone, fullscreen_flags=('+set', 'r_fullscreen', '1')))
register(Emulator('dxx-rebirth', launch_standalone, fullscreen_flags=('--fullscreen',)))
register(Emulator('ecwolf', launch_standalone, fullscreen_flags=('--fullscreen',)))
register(Emulator('etlegacy', launch_standalone, fullscreen_flags=('+set', 'r_fullscreen', '1')))
register(Emulator('hcl', launch_standalone))
register(Emulator('hurrican', launch_standalone, fullscreen_flags=('--fullscreen',)))
register(Emulator('iortcw', launch_standalone, fullscreen_flags=('+set', 'r_fullscreen', '1')))
register(Emulator('moonlight', launch_standalone, binaries=('moonlight',)))
register(Emulator('mugen', launch_standalone, fullscreen_flags=('-f',)))
register(Emulator('odcommander', launch_standalone))
register(Emulator('openjk', launch_standalone, fullscreen_flags=('+set', 'r_fullscreen', '1')))
register(Emulator('openjkdf2', launch_standalone, fullscreen_flags=('+set', 'r_fullscreen', '1')))
register(Emulator('openmohaa', launch_standalone, fullscreen_flags=('+set', 'r_fullscreen', '1')))
register(Emulator('raze', launch_standalone, binaries=('raze',), fullscreen_flags=('-fullscreen',)))
register(Emulator('sdlpop', launch_standalone, fullscreen_flags=('--fullscreen',)))
register(Emulator('taradino', launch_standalone))
register(Emulator('tr1x', launch_standalone))
register(Emulator('tyrian', launch_standalone))
register(Emulator('vkquake', launch_standalone, fullscreen_flags=('-fullscreen',)))
register(Emulator('vkquake2', launch_standalone, fullscreen_flags=('-fullscreen',)))
register(Emulator('vkquake3', launch_standalone, fullscreen_flags=('-fullscreen',)))
register(Emulator('xash3d_fwgs', launch_standalone, fullscreen_flags=('-fullscreen',)))
register(Emulator('yquake2', launch_standalone, binaries=('yquake2',), fullscreen_flags=('-fullscreen',)))
register(Emulator('fceux', launch_standalone, binaries=('fceux',)))
register(Emulator('mednafen', launch_standalone, binaries=('mednafen',)))
register(Emulator('desmume', launch_standalone, binaries=('desmume',)))
register(Emulator('nestopia', launch_standalone, binaries=('nestopia',)))
register(Emulator('virtualjaguar', launch_standalone, binaries=('virtualjaguar',)))
