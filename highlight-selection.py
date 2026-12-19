# kitty watcher: select text with the mouse and every other occurrence of it in
# that window (scrollback included) is highlighted, like VS Code. Any left click
# clears it. Wired up via `watcher highlight-selection.py` in kitty.conf.
# kitty has no "selection changed" event, so on_load wraps three kitty methods.
# Colors: mark1_background / mark1_foreground in kitty.conf.
# Self-check: kitty +launch ~/.config/kitty/highlight-selection.py
import base64
from time import monotonic

from kitty.window import Window

MAX_LEN = 200  # same cap as VS Code


def highlight(window, text):
    window.remove_marker()
    text = text.strip()
    # ponytail: kitty marks one screen line at a time, so multi-line selections are
    # skipped and an occurrence that wraps onto the next line is not found
    if text and '\n' not in text and len(text) <= MAX_LEN:
        window.set_marker(('itext', '1', text))


def on_load(boss, data):
    released = {}  # window id -> time of the last left button release
    select, mouse, clipboard = boss.set_primary_selection, Window.on_mouse_event, Window.clipboard_control

    def set_primary_selection():  # kitty calls this when a mouse selection ends
        select()
        w = boss.active_window
        if w is not None and not w.destroyed:
            highlight(w, w.text_for_selection())

    def on_mouse_event(self, event):
        if event['button'] == 0:
            if event['repeat_count'] > 0:
                self.remove_marker()
            else:
                released[self.id] = monotonic()
        return mouse(self, event)

    # Programs that take over the mouse (Claude Code fullscreen, vim, tmux) make
    # their own selection and only tell kitty by copying it (OSC 52) on release.
    def clipboard_control(self, data, is_partial=False):
        clipboard(self, data, is_partial)
        if is_partial is False and monotonic() - released.get(self.id, -9) < 1:
            payload = bytes(data).partition(b';')[2]
            if payload != b'?':
                highlight(self, base64.b64decode(payload + b'==').decode('utf-8', 'replace'))

    boss.set_primary_selection = set_primary_selection
    Window.on_mouse_event, Window.clipboard_control = on_mouse_event, clipboard_control


if __name__ == '__main__':
    from types import SimpleNamespace

    from kitty.fast_data_types import Screen, set_boss, set_options
    from kitty.options.types import defaults

    set_options(defaults)
    w = Window.__new__(Window)
    w.id, w.destroyed, w.current_marker_spec = 1, False, None
    w.screen = Screen(None, 4, 20, 100, 10, 20)
    w.clipboard_request_manager = SimpleNamespace(parse_osc_52=lambda *a: None)
    boss = SimpleNamespace(active_window=w, set_primary_selection=lambda: None)
    set_boss(boss)
    on_load(boss, {})
    w.screen.draw('foo bar'), w.screen.linefeed(), w.screen.carriage_return(), w.screen.draw('a FOO b')

    def marked():
        return sorted((y, x) for x, y, m in w.screen.marked_cells())

    def button(count):
        w.on_mouse_event({'button': 0, 'repeat_count': count, 'mods': 0, 'grabbed': True})

    both = [(0, 0), (0, 1), (0, 2), (1, 2), (1, 3), (1, 4)]
    w.screen.start_selection(0, 0), w.screen.update_selection(2, 0, False, True)
    assert marked() == both, marked()
    button(1)
    assert marked() == []
    w.clipboard_control(memoryview(b'c;Zm9v'))  # copy with no mouse release before it
    assert marked() == []
    button(-1), w.clipboard_control(memoryview(b'c;Zm9v'))
    assert marked() == both, marked()
    button(1), button(-1), w.clipboard_control(memoryview(b'c;' + base64.b64encode(b'foo\na')))
    assert marked() == []
    print('ok')
