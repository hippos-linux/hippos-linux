from __future__ import annotations

import subprocess
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from emulatorlauncher_shared import _conf_value, _game_setting, _log

_POWER_MODE_TOOL = '/usr/lib/hippos/hippos-power-mode'
_TDP_TOOL = '/usr/lib/hippos/hippos-tdp'
_FAN_TOOL = '/usr/lib/hippos/hippos-fan'
_PERF_TOOL = '/usr/lib/hippos/hippos-perf'

_PROFILE_SETTLE_SECONDS = 2

def _run_tool(*args: str) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(list(args), capture_output=True, text=True, check=False)
    for line in (result.stdout + result.stderr).splitlines():
        _log.info("%s", line)
    return result

def _run_detached(*args: str) -> None:
    subprocess.Popen(
        list(args),
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True,
    )

@contextmanager
def game_power_settings(conf: dict[str, str], system: str, rom: Path) -> Iterator[None]:
    power_mode = _game_setting(conf, system, rom, 'powermode') or _conf_value(conf, 'global.game_powermode', 'default')
    power_thread = threading.Thread(target=_run_tool, args=(_POWER_MODE_TOOL, power_mode), daemon=True)
    power_thread.start()

    profile = _game_setting(conf, system, rom, 'platformprofile')
    tdp = _game_setting(conf, system, rom, 'tdp')
    if profile or tdp:
        power_thread.join()
        _run_tool(_TDP_TOOL, 'save')

    profile_changed = False
    previous_profile = ''
    if profile:
        previous_profile = subprocess.run(
            [_TDP_TOOL, 'profile'], capture_output=True, text=True, check=False,
        ).stdout.strip()
        profile_changed = _run_tool(_TDP_TOOL, 'profile', profile).returncode == 0
        if not profile_changed:
            _log.info("Platform profile %s not applied (unsupported or already active)", profile)

    fan_profile = _game_setting(conf, system, rom, 'fanprofile')
    if fan_profile:
        _run_tool(_FAN_TOOL, 'set', fan_profile)

    tdp_thread: threading.Thread | None = None
    if tdp:
        settle = str(_PROFILE_SETTLE_SECONDS if profile_changed else 0)
        tdp_thread = threading.Thread(target=_run_tool, args=(_TDP_TOOL, 'set', tdp, settle), daemon=True)
        tdp_thread.start()

    try:
        yield
    finally:
        power_thread.join()
        if tdp_thread is not None:
            tdp_thread.join()

        _run_tool(_PERF_TOOL, 'end-game')

        if profile_changed:
            restore_profile = _conf_value(conf, 'global.platformprofile', '') or previous_profile
            if restore_profile:
                _run_tool(_TDP_TOOL, 'profile', restore_profile)
        if fan_profile or profile_changed:
            _run_tool(_FAN_TOOL, 'apply')

        _run_detached(_TDP_TOOL, 'restore', str(_PROFILE_SETTLE_SECONDS))

        if power_mode != 'default':
            _run_tool(_POWER_MODE_TOOL, 'default')
