from __future__ import annotations

import shlex
from pathlib import Path
from shutil import which

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _load_hippos_conf,
    _log,
    _run_game_command,
    generate_sdl_game_controller_config,
    _require_emulator_bin,
)

from hippos_launcher_sync import CLIENT_ENTRY
from hippos_desktop_entries import read_desktop_file
import hippos_flatpak_apps
import hippos_quiver
from emulatorlauncher_registry import Emulator, register

LUTRISVIEW = '/usr/lib/hippos/lutrisview'
LUTRISVIEW_THEME = '/usr/share/emulationstation/themes/es-theme-hippos'

def launch_sh(ctx: LaunchContext) -> int:
    if ctx.rom.suffix == '.flatpak':
        return launch_flatpak(ctx)
    rom = ctx.rom
    script = (rom / 'run.sh') if rom.is_dir() and (rom / 'run.sh').exists() else rom
    if not script.exists():
        return 1
    mode = script.stat().st_mode
    if not (mode & 0o111):
        try:
            script.chmod(mode | 0o111)
        except PermissionError:
            pass
    conf = _load_hippos_conf()
    env = _build_game_env(conf, ctx)
    env['SDL_GAMECONTROLLERCONFIG'] = generate_sdl_game_controller_config(ctx.controllers)
    result = _run_game_command(ctx, ['/bin/bash', str(script)], env,
                               cwd=script.parent)
    return result.returncode

def launch_flatpak(ctx: LaunchContext) -> int:
    try:
        app_id = ctx.rom.read_text(encoding='utf-8').strip()
    except OSError as exc:
        _log.error("Could not read Flatpak app ID from %s: %s", ctx.rom, exc)
        return 1
    if not app_id:
        _log.error("Empty Flatpak app ID in %s", ctx.rom)
        return 1
    conf = _load_hippos_conf()
    env = _build_game_env(conf, ctx)
    env['SDL_JOYSTICK_HIDAPI_XBOX'] = '0'
    cmd = hippos_flatpak_apps.run_command(app_id)
    _log.info("Launching Flatpak: %s", app_id)
    result = _run_game_command(ctx, cmd, env)
    return result.returncode

CHROMIUM_BROWSERS = frozenset({
    'chromium', 'chromium-browser', 'google-chrome', 'google-chrome-stable',
    'brave-browser', 'microsoft-edge', 'microsoft-edge-stable', 'vivaldi', 'vivaldi-stable',
    'org.chromium.Chromium', 'com.google.Chrome', 'com.brave.Browser', 'com.microsoft.Edge', 'com.vivaldi.Vivaldi',
})

def _kiosk_command(command: str) -> str:
    try:
        words = shlex.split(command)
    except ValueError:
        return command
    starts_browser = bool(words) and (Path(words[0]).name in CHROMIUM_BROWSERS
                                      or (Path(words[0]).name == 'flatpak' and CHROMIUM_BROWSERS & set(words)))
    return f'{command} --kiosk' if starts_browser and '--kiosk' not in words else command

def _run_desktop_app(ctx: LaunchContext, cmd: list[str]) -> int:
    conf = _load_hippos_conf()
    env = _build_game_env(conf, ctx)
    env['SDL_GAMECONTROLLERCONFIG'] = generate_sdl_game_controller_config(ctx.controllers)
    _log.info("Launching %s", ' '.join(cmd))
    return _run_game_command(ctx, cmd, env).returncode

def launch_desktopshortcuts(ctx: LaunchContext) -> int:
    try:
        desktop_file = Path(ctx.rom.read_text(encoding='utf-8').strip())
    except OSError as exc:
        _log.error("Could not read desktop file path from %s: %s", ctx.rom, exc)
        return 1
    app = read_desktop_file(desktop_file)
    if app is None:
        _log.error("No launchable application in %s", desktop_file)
        return 1
    return _run_desktop_app(ctx, ['/bin/sh', '-c', _kiosk_command(app.command)])

def launch_webapp(ctx: LaunchContext) -> int:
    if ctx.rom.suffix == '.flatpak':
        return launch_flatpak(ctx)
    if ctx.rom.suffix == '.sh':
        return launch_sh(ctx)
    from hippos_webapps import ADD_WEBAPP_URL, WEBAPP_PROFILES, WEBAPPS_BIN, chromium_command, read_webapp
    url = read_webapp(ctx.rom)
    if url is None:
        _log.error("No address in %s", ctx.rom)
        return 1
    if url == ADD_WEBAPP_URL:
        return _run_desktop_app(ctx, [str(WEBAPPS_BIN), 'dialog'])
    chromium = which('chromium')
    if chromium is None:
        _log.error("Web apps need Chromium; add one through Linux Apps or the Content Downloader to install it")
        return 1
    profile = WEBAPP_PROFILES / ctx.rom.stem
    profile.mkdir(parents=True, exist_ok=True)
    return _run_desktop_app(ctx, chromium_command(chromium, url, profile, kiosk=True))

def launch_heroic(ctx: LaunchContext) -> int:
    wrapper = Path('/usr/lib/hippos/hippos-heroic')
    if not wrapper.exists():
        _log.error("Heroic wrapper not found: %s", wrapper)
        return 1
    try:
        entry = ctx.rom.read_text(encoding='utf-8').strip()
    except OSError as exc:
        _log.error("Could not read Heroic launcher from %s: %s", ctx.rom, exc)
        return 1
    if not entry:
        _log.error("Empty Heroic launcher in %s", ctx.rom)
        return 1
    conf = _load_hippos_conf()
    env = _build_game_env(conf, ctx)
    cmd = [str(wrapper), str(ctx.rom)]
    _log.info("Launching Heroic: %s", entry)
    result = _run_game_command(ctx, cmd, env)
    return result.returncode

def launch_lutris(ctx: LaunchContext) -> int:
    try:
        target = ctx.rom.read_text(encoding='utf-8').strip()
    except OSError as exc:
        _log.error("Could not read Lutris launcher from %s: %s", ctx.rom, exc)
        return 1
    if target != CLIENT_ENTRY and not target.isdigit():
        _log.error("Not a Lutris game id in %s: %r", ctx.rom, target)
        return 1
    conf = _load_hippos_conf()
    env = _build_game_env(conf, ctx)
    env['XDG_CONFIG_HOME'] = '/userdata/system/.config'
    env['XDG_DATA_HOME'] = '/userdata/.local/share'
    env['XDG_CACHE_HOME'] = '/userdata/.cache'
    env['PATH'] = f"{env.get('PATH', '')}:/usr/local/games:/usr/games"
    if target == CLIENT_ENTRY:
        env['LUTRISVIEW_THEME'] = LUTRISVIEW_THEME
        cmd = [LUTRISVIEW]
    else:
        cmd = ['lutris', f'lutris:rungameid/{target}']
    _log.info("Launching Lutris: %s", target)
    return _run_game_command(ctx, cmd, env).returncode

def launch_quiver(ctx: LaunchContext) -> int:
    try:
        target = ctx.rom.read_text(encoding='utf-8').strip()
    except OSError as exc:
        _log.error("Could not read Quiver launcher from %s: %s", ctx.rom, exc)
        return 1
    if not target:
        _log.error("Empty Quiver launcher in %s", ctx.rom)
        return 1
    conf = _load_hippos_conf()
    env = _build_game_env(conf, ctx)
    cmd = list(hippos_quiver.LAUNCH_COMMAND)
    if target != CLIENT_ENTRY:
        cmd += ['--run', target]
    _log.info("Launching Quiver: %s", target)
    return _run_game_command(ctx, cmd, env).returncode

def launch_pygame(ctx: LaunchContext) -> int:
    pygame_dir = Path('/opt/emulators/python-pygame2')
    conf = _load_hippos_conf()
    env = _build_game_env(conf, ctx)
    env['SDL_GAMECONTROLLERCONFIG'] = generate_sdl_game_controller_config(ctx.controllers)
    if pygame_dir.exists():
        env['PYTHONPATH'] = str(pygame_dir) + ':' + env.get('PYTHONPATH', '')
        libs = str(pygame_dir / 'pygame.libs')
        env['LD_LIBRARY_PATH'] = libs + ':' + env.get('LD_LIBRARY_PATH', '')
    result = _run_game_command(ctx, ['python3', str(ctx.rom)], env,
                               cwd=ctx.rom.parent)
    return result.returncode

def launch_pyxel(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('pyxel')
    conf = _load_hippos_conf()
    cmd = [str(bin_path), 'play' if ctx.rom.suffix == '.pyxapp' else 'run', str(ctx.rom)]
    env = _build_game_env(conf, ctx)
    env['PYTHONPATH'] = str(bin_path.parent.parent)
    result = _run_game_command(ctx, cmd, env)
    return result.returncode

register(Emulator('sh', launch_sh, writes_to_rom=True, hud_wrapper=True, hotkeys='shell'))
register(Emulator('python-pygame2', launch_pygame, hotkeys='pygame'))
register(Emulator('python-pyxel', launch_pyxel, hotkeys='pyxel'))
register(Emulator('flatpak', launch_flatpak, binaries=('flatpak',), hud_wrapper=True))
register(Emulator('desktopshortcuts', launch_desktopshortcuts, hotkeys='shell'))
register(Emulator('webapp', launch_webapp, hotkeys='shell'))
register(Emulator('heroic', launch_heroic, binaries=('heroic',)))
register(Emulator('lutris', launch_lutris))
register(Emulator('quiver', launch_quiver))
register(Emulator('pyxel', launch_pyxel, binaries=('pyxel',), packages=('python-pyxel',), writes_to_rom=True))
register(Emulator('pygame', launch_pygame, writes_to_rom=True))
