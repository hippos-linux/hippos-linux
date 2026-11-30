from __future__ import annotations

import json
import os
import socket
from pathlib import Path
from typing import Any

CONTEXT_FILE        = Path('/run/hippos/hotkeys.context')
KEYBOARD_SHOWN_FILE = Path('/run/hippos/keyboard.shown')
CONTROL_SOCKET      = Path('/run/hippos/hotkeys.sock')

RELOAD   = 'reload'
KEYBOARD = 'keyboard'
PRESS    = 'press'


def send_to_daemon(*words: str) -> bool:
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
        try:
            sock.sendto(' '.join(words).encode(), str(CONTROL_SOCKET))
        except OSError:
            return False
    return True


def new_context(name: str, keys: dict[str, Any], disable_common: bool = False) -> None:
    CONTEXT_FILE.parent.mkdir(parents=True, exist_ok=True)
    data: dict[str, Any] = {'name': name, 'keys': keys}
    if disable_common:
        data['common_disabled'] = True
    tmp_path = CONTEXT_FILE.with_suffix('.tmp')
    tmp_path.write_text(json.dumps(data))
    os.replace(tmp_path, CONTEXT_FILE)
    KEYBOARD_SHOWN_FILE.unlink(missing_ok=True)
    send_to_daemon(RELOAD)


def default_context() -> None:
    CONTEXT_FILE.unlink(missing_ok=True)
    KEYBOARD_SHOWN_FILE.unlink(missing_ok=True)
    send_to_daemon(RELOAD)


def reload() -> None:
    send_to_daemon(RELOAD)


def set_keyboard_shown(shown: bool) -> None:
    if shown:
        KEYBOARD_SHOWN_FILE.touch()
    else:
        KEYBOARD_SHOWN_FILE.unlink(missing_ok=True)
    send_to_daemon(KEYBOARD)


def press_keys(names: list[str]) -> bool:
    return send_to_daemon(PRESS, *names)
