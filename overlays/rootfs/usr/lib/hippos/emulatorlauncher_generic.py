from __future__ import annotations

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _load_hippos_conf,
    _log,
    _run_game_command,
    _require_emulator_bin,
)

from HipposPaths import SAVES
from emulatorlauncher_registry import Emulator, lookup, register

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
