# kitty watcher: when macOS switches between light and dark mode, instantly
# re-roll every window with a random theme from the matching pool in
# ~/.config/kitty/themes/ (light-*.conf / dark-*.conf), and retint its tab.
# Event-driven: macOS notifies kitty, no polling involved. Wired up via
# `watcher theme-watcher.py` in kitty.conf.
# kitty's own on_color_scheme_preference_change callback is not used: it fires when
# a window's background color changes, not when macOS changes. on_load wraps the
# kitty method that receives the macOS event instead.
# Test: kitten @ action simulate_color_scheme_preference_change dark   (or light)
import glob
import os
import random

THEME_DIR = os.path.expanduser('~/.config/kitty/themes')


def _first(path, key):
    try:
        with open(path) as f:
            for line in f:
                parts = line.split()
                if len(parts) >= 2 and parts[0] == key:
                    return parts[1]
    except OSError:
        pass
    return ''


def _apply_random(boss, window, is_dark):
    prefix = 'dark-' if is_dark else 'light-'
    themes = glob.glob(os.path.join(THEME_DIR, prefix + '*.conf'))
    if not themes:
        return
    theme = random.choice(themes)
    # --configured: also the base background, which fills the padding around splits
    boss.call_remote_control(window, ('set-colors', '--configured', f'--match=id:{window.id}', theme))
    accent = _first(theme, 'cursor') or _first(theme, 'foreground')
    dim = _first(theme, 'color0')
    bg = _first(theme, 'background')
    if accent and bg:
        boss.call_remote_control(window, (
            'set-tab-color', f'--match=window_id:{window.id}',
            f'active_bg={accent}', f'active_fg={bg}',
            f'inactive_bg={dim or bg}', f'inactive_fg={accent}',
        ))


def on_load(boss, data):
    original = boss.on_system_color_scheme_change

    def on_system_color_scheme_change(appearance, is_initial_value):
        original(appearance, is_initial_value)
        if not is_initial_value:
            for window in tuple(boss.all_windows):
                _apply_random(boss, window, appearance == 'dark')

    boss.on_system_color_scheme_change = on_system_color_scheme_change
