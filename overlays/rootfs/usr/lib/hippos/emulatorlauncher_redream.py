from __future__ import annotations

from emulatorlauncher_shared import (
    _game_value,
    LaunchContext,
    _build_game_env,
    _load_es_input_configs,
    _load_hippos_conf,
    _pick_es_profile,
    _run_game_command,
    _require_emulator_bin,
)

from HipposPaths import SAVES
from emulatorlauncher_registry import Emulator, register

def launch_redream(ctx: LaunchContext) -> int:
    bin_path = _require_emulator_bin('redream')
    (SAVES / ctx.system).mkdir(parents=True, exist_ok=True)
    conf      = _load_hippos_conf()
    profiles  = _load_es_input_configs()
    cfg_dir   = bin_path.parent
    cfg_file  = cfg_dir / 'redream.cfg'

    w, h = ctx.resolution if ctx.resolution else (1920, 1080)

    _btn_map = {'a': 'b', 'b': 'a', 'x': 'y', 'y': 'x', 'start': 'start', 'select': 'menu', 'pageup': 'turbo'}
    _hat_map = {'up': 0, 'down': 1, 'left': 2, 'right': 3}

    lines: list[str] = [
        f'gamedir={SAVES / ctx.system}',
        'mode=exclusive fullscreen',
        'fullmode=exclusive fullscreen',
    ]
    seen_guids: set[str] = set()
    for ctrl in ctx.controllers[:4]:
        lines.append(f'port{ctrl.index}=dev:{4 + ctrl.index},desc:{ctrl.guid},type:controller')
        if ctrl.guid in seen_guids:
            continue
        seen_guids.add(ctrl.guid)
        profile = _pick_es_profile(profiles, ctrl)
        profile_str = f'profile{ctrl.index}=name:{ctrl.guid},type:controller,deadzone:12,crosshair:1,'
        if profile:
            for inp in profile.inputs.values():
                if inp.type == 'button' and inp.name in _btn_map:
                    profile_str += f'{_btn_map[inp.name]}:joy{inp.code},'
                elif inp.type == 'button' and inp.name == 'l2':
                    profile_str += f'ltrig:joy{inp.code},'
                elif inp.type == 'button' and inp.name == 'r2':
                    profile_str += f'rtrig:joy{inp.code},'
                elif inp.type == 'button' and inp.name in _hat_map:
                    profile_str += f'dpad_{inp.name}:joy{inp.code},'
                elif inp.type == 'hat' and inp.name in _hat_map:
                    profile_str += f'dpad_{inp.name}:hat{_hat_map[inp.name]},'
                elif inp.type == 'axis' and inp.name == 'l2':
                    profile_str += f'ltrig:+axis{inp.code},'
                elif inp.type == 'axis' and inp.name == 'r2':
                    profile_str += f'rtrig:+axis{inp.code},'
                elif inp.type == 'axis' and inp.name == 'joystick1left':
                    profile_str += f'ljoy_left:-axis{inp.code},ljoy_right:+axis{inp.code},'
                elif inp.type == 'axis' and inp.name == 'joystick1up':
                    profile_str += f'ljoy_up:-axis{inp.code},ljoy_down:+axis{inp.code},'
        profile_str += 'exit:f10'
        lines.append(profile_str)

    lines += [
        f'width={w}', f'height={h}', f'fullwidth={w}', f'fullheight={h}',
        f'res={_game_value(conf, ctx, "redreamResolution", "2")}',
        f'aspect={_game_value(conf, ctx, "redreamRatio", "4:3")}',
        f'frameskip={_game_value(conf, ctx, "redreamFrameSkip", "0")}',
        f'vsync={_game_value(conf, ctx, "redreamVsync", "0")}',
        f'renderer={_game_value(conf, ctx, "redreamRender", "hle_perstrip")}',
        f'region={_game_value(conf, ctx, "redreamRegion", "usa")}',
        f'language={_game_value(conf, ctx, "redreamLanguage", "english")}',
        f'broadcast={_game_value(conf, ctx, "redreamBroadcast", "ntsc")}',
        f'cable={_game_value(conf, ctx, "redreamCable", "vga")}',
    ]
    cfg_file.write_text('\n'.join(lines) + '\n')

    cmd = [str(bin_path), str(ctx.rom)]
    env = _build_game_env(conf, ctx)
    env['SDL_JOYSTICK_HIDAPI'] = '0'
    env['SDL_AUDIODRIVER']     = 'alsa'
    result = _run_game_command(ctx, cmd, env)
    return result.returncode

register(Emulator('redream', launch_redream, binaries=('redream',)))
