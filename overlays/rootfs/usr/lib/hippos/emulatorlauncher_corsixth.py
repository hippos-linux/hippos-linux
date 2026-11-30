from __future__ import annotations

import locale
from pathlib import Path

from emulatorlauncher_shared import (
    LaunchContext,
    _build_game_env,
    _conf_value,
    _load_hippos_conf,
    _run_game_command,
    _require_emulator_bin,
)

from HipposPaths import CONFIGS, SAVES, USERDATA
from emulatorlauncher_registry import Emulator, register

def launch_corsixth(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('corsixth', 'corsix-th', 'CorsixTH')
    cfg_dir      = CONFIGS / 'corsixth'
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg_file     = cfg_dir / 'config.txt'
    hospital_dir = USERDATA / 'roms' / 'corsixth'
    saves_dir    = SAVES / 'corsixth'
    screenshots  = USERDATA / 'screenshots'
    saves_dir.mkdir(parents=True, exist_ok=True)

    w, h = ctx.resolution if ctx.resolution else (1920, 1080)
    conf = _load_hippos_conf()

    _lang_map = {
        'en_US': 'en', 'en_GB': 'en', 'fr_FR': 'fr', 'oc_FR': 'fr',
        'de_DE': 'de', 'es_ES': 'es', 'es_MX': 'es', 'it_IT': 'it',
        'nl_NL': 'nl', 'ru_RU': 'ru', 'sv_SE': 'sv', 'cs_CZ': 'cs',
        'fi_FI': 'fi', 'pl_PL': 'pl', 'hu_HU': 'hu', 'pt_PT': 'pt',
        'pt_BR': 'br', 'zh_CN': 'zhs', 'zh_TW': 'zht', 'ko_KR': 'ko',
        'nb_NO': 'nb', 'nn_NO': 'nb',
    }
    try:
        sys_lang = locale.getdefaultlocale()[0] or 'en_US'
    except Exception:
        sys_lang = 'en_US'
    cth_lang = _lang_map.get(sys_lang[:5], 'en')

    font_path = Path('/usr/share/fonts/dejavu/DejaVuSans.ttf')

    with cfg_file.open('w') as f:
        f.write('check_for_updates = false\n')
        f.write(f'theme_hospital_install = [[{hospital_dir}]]\n')
        if font_path.exists():
            f.write(f'unicode_font = [[{font_path}]]\n')
        f.write(f'savegames = [[{saves_dir}]]\n')
        f.write(f'screenshots = [[{screenshots}]]\n')
        f.write('fullscreen = true\n')
        f.write(f'width = {w}\n')
        f.write(f'height = {h}\n')
        f.write(f'use_new_graphics = {_conf_value(conf, "cth_new_graphics", "true")}\n')
        f.write(f'free_build_mode = {_conf_value(conf, "cth_free_build_mode", "false")}\n')
        f.write(f'play_intro = {_conf_value(conf, "cth_play_intro", "true")}\n')
        f.write(f'language = [[{cth_lang}]]\n')
        mp3_dir = hospital_dir / 'MP3'
        if mp3_dir.exists():
            f.write(f'audio_music = [[{mp3_dir}]]\n')
        else:
            f.write('audio_music = nil\n')

    cmd = [str(bin_path), f'--config-file={cfg_file}']
    env = _build_game_env(conf, ctx)
    result = _run_game_command(ctx, cmd, env)
    return result.returncode

register(Emulator('corsixth', launch_corsixth))
