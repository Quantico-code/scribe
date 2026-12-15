"""Run one recipe on a worker thread. Import desktop APIs only when needed."""

import re
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from io import BytesIO
from urllib.parse import quote
from uuid import uuid4

from vision import dhash, hamming, make_thumb


_VARIABLE = re.compile(r'\{\{([a-z0-9_]+)\}\}')


def substitute(text: str, values: dict[str, str]) -> str:
    def replace(match):
        name = match[1]
        if name not in values:
            raise ValueError(f'Missing value for {name}')
        return values[name]

    return _VARIABLE.sub(replace, text)


def _wait(seconds, stop_flag):
    end = time.monotonic() + seconds
    while not stop_flag.is_set():
        remaining = end - time.monotonic()
        if remaining <= 0:
            return
        stop_flag.wait(min(remaining, 0.1))


_MODIFIERS = {
    'cmd': ('command', 0x100000, 55),
    'command': ('command', 0x100000, 55),
    'ctrl': ('ctrl', 0x40000, 59),
    'control': ('ctrl', 0x40000, 59),
    'alt': ('alt', 0x80000, 58),
    'option': ('alt', 0x80000, 58),
    'shift': ('shift', 0x20000, 56),
}
_KEY_ALIASES = {'return': 'enter', 'escape': 'esc', 'del': 'delete'}


def _split_combo(combo):
    parts = combo.split('+')
    modifiers = []
    index = 0
    while index < len(parts) - 1 and parts[index].lower() in _MODIFIERS:
        modifiers.append(parts[index].lower())
        index += 1
    return modifiers, '+'.join(parts[index:])


def _mac_chord(modifiers, key, stop_flag):
    """Send one chord with explicit flags, so stale modifiers cannot leak in."""
    if stop_flag.is_set():
        return
    import Quartz
    import pyautogui

    mapping = pyautogui.platformModule.keyboardMapping
    name = _KEY_ALIASES.get(key.lower(), key.lower()) if len(key) > 1 else key
    if len(name) == 1:
        keycode = mapping.get(name)
        if keycode is None:
            keycode = mapping.get(name.lower())
        needs_shift = pyautogui.isShiftCharacter(name)
    else:
        keycode = mapping.get(name)
        needs_shift = False
    if keycode is None:
        raise RuntimeError('Key not implemented.')

    held = []
    seen = set()
    for raw in modifiers:
        modifier, mask, fallback = _MODIFIERS[raw.lower()]
        if modifier in seen:
            continue
        seen.add(modifier)
        held.append((mapping.get(modifier, fallback), mask))
    if needs_shift and 'shift' not in seen:
        held.append((mapping.get('shift', 56), 0x20000))

    def post(code, down, flags):
        event = Quartz.CGEventCreateKeyboardEvent(None, code, down)
        Quartz.CGEventSetFlags(event, flags)
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)

    flags = 0
    pressed = []
    try:
        for code, mask in held:
            flags |= mask
            post(code, True, flags)
            pressed.append((code, mask))
            time.sleep(0.025)
        post(keycode, True, flags)
        time.sleep(0.03)
        post(keycode, False, flags)
        time.sleep(0.02)
    finally:
        for code, mask in reversed(pressed):
            flags &= ~mask
            post(code, False, flags)
            time.sleep(0.015)


def _press(combo, stop_flag):
    if sys.platform == 'darwin':
        modifiers, key = _split_combo(combo)
        _mac_chord(modifiers, key, stop_flag)
        return

    import pyautogui as gui

    *modifiers, key = combo.split('+')
    held = []
    try:
        for modifier in modifiers:
            if stop_flag.is_set():
                return
            if modifier == 'cmd':
                modifier = 'command'
            gui.keyDown(modifier, _pause=False)
            held.append(modifier)
        if not stop_flag.is_set():
            gui.press(key, _pause=False)
    finally:
        for modifier in reversed(held):
            gui.keyUp(modifier, _pause=False)


def _copy_text(text, stop_flag):
    """Put text on the clipboard using stdin, and stop waiting if cancelled."""
    proc = subprocess.Popen(['/usr/bin/pbcopy'], stdin=subprocess.PIPE,
                            env={'LC_ALL': 'en_US.UTF-8'})
    try:
        proc.stdin.write(text.encode('utf-8'))
        proc.stdin.close()
    except BrokenPipeError:
        pass
    deadline = time.monotonic() + 0.75
    while proc.poll() is None:
        if stop_flag.is_set() or time.monotonic() >= deadline:
            proc.kill()
            proc.wait()
            return False
        time.sleep(0.02)
    if proc.returncode != 0:
        raise RuntimeError('The clipboard is not available.')
    return not stop_flag.is_set()


def _tap_ascii(char, stop_flag):
    if sys.platform == 'darwin':
        import pyautogui

        modifiers = ['shift'] if pyautogui.isShiftCharacter(char) else []
        _mac_chord(modifiers, char, stop_flag)
        return True
    import pyautogui as gui

    gui.write(char, _pause=False)
    return True


def _type_text(text, stop_flag):
    if text.isascii():
        for char in text:
            if stop_flag.is_set():
                return
            _tap_ascii(char, stop_flag)
            # Let the target app process each key before the next one.
            if stop_flag.wait(0.025):
                return
    else:
        # Pass text on stdin, never in a process argument or a log.
        if _copy_text(text, stop_flag):
            _press('cmd+v', stop_flag)


def _act(action, values, stop_flag):
    kind = action['type']
    if kind == 'wait':
        _wait(action['ms'] / 1000, stop_flag)
        return

    if stop_flag.is_set():
        return
    if kind == 'type':
        _type_text(substitute(action['text'], values), stop_flag)
        return
    if kind == 'press':
        _press(action['key'], stop_flag)
        return

    import pyautogui as gui

    if kind in ('click', 'rightClick', 'doubleClick'):
        x, y = action['x'], action['y']
        gui.moveTo(x, y, _pause=False)
        if not stop_flag.wait(0.35):
            getattr(gui, kind)(x, y, _pause=False)
    elif kind == 'scroll':
        gui.scroll(action['clicks'], _pause=False)
    else:
        raise ValueError('Unknown action.')


class Replayer:
    def __init__(self, tolerance=12):
        self.tolerance = tolerance
        self.run_id = uuid4().hex
        self._lock = threading.Lock()
        self._stop = None
        self._cancelled = False
        self._waiting = False
        self._answer = None
        self._shots = {}

    def control(self, action):
        with self._lock:
            if action == 'stop':
                self._cancelled = True
                if self._stop is not None:
                    self._stop.set()
            elif action not in ('continue', 'skip'):
                raise ValueError('Use continue, skip or stop.')
            elif self._waiting and self._answer is None:
                self._answer = action

    def shot(self, step_id, which) -> bytes:
        with self._lock:
            return self._shots[step_id, which]

    def _check(self, recipe_id, step, on_event, stop_flag):
        if not step.before:
            return 'continue'
        import store
        from capture import take_shot

        expected = store.shot_path(recipe_id, step.before)
        if not expected.is_file():
            return 'continue'
        reference = step.expectBefore
        if reference is None:
            reference = dhash(expected.read_bytes())
        with BytesIO() as now:
            take_shot(now)
            if stop_flag.is_set():
                return 'stop'
            if hamming(dhash(now.getvalue()), reference) <= self.tolerance:
                return 'continue'
            thumbs = {'now': make_thumb(now), 'expect': make_thumb(expected)}

        with self._lock:
            for which, data in thumbs.items():
                self._shots[step.id, which] = data
            self._answer = None
            self._waiting = True
        try:
            url = f'/api/shot/{self.run_id}/{quote(step.id, safe="")}?which='
            deadline = time.monotonic() + 120
            on_event('mismatch', {'stepId': step.id, 'nowThumb': url + 'now',
                                  'expectThumb': url + 'expect'})
            while not stop_flag.is_set():
                with self._lock:
                    if self._answer:
                        return self._answer
                left = deadline - time.monotonic()
                if left <= 0:
                    break
                stop_flag.wait(min(left, 0.05))
            return 'stop'
        finally:
            with self._lock:
                self._waiting = False

    def run(self, recipe_id, values, on_event, stop_flag):
        import store

        with self._lock:
            self._stop = stop_flag
            if self._cancelled:
                stop_flag.set()
        record = {'id': self.run_id, 'recipeId': recipe_id, 'recipeName': '',
                  'startedAt': datetime.now(timezone.utc).isoformat(),
                  'status': 'failed', 'values': {}, 'log': []}

        def log(message):
            record['log'].append(message)
            on_event('log', {'message': message})

        try:
            recipe = store.load_recipe(recipe_id)
            record['recipeName'] = recipe.name
            for var in recipe.variables:
                if var.name not in values or (var.secret and not values[var.name]):
                    raise ValueError('A required value is missing.')
                record['values'][var.name] = '***' if var.secret else values[var.name]
            total = len(recipe.steps)
            for index, step in enumerate(recipe.steps, 1):
                if stop_flag.is_set():
                    break
                on_event('progress', {'step': index, 'total': total})
                decision = self._check(recipe_id, step, on_event, stop_flag)
                if decision == 'stop' or stop_flag.is_set():
                    stop_flag.set()
                    break
                if decision == 'skip':
                    log(f'Skipped step {index}.')
                    continue
                # Descriptions, key names and exception details can contain input.
                log(f'Step {index} of {total}: {step.action["type"]}.')
                _act(step.action, values, stop_flag)
                if index < total:
                    stop_flag.wait(0.08)
            record['status'] = 'stopped' if stop_flag.is_set() else 'success'
        except PermissionError:
            log('Screen Recording is off for Terminal or Python. Open System Settings > Privacy & Security > Screen Recording and turn it on.')
        except Exception:
            log('Scribe could not complete the run. Check the recipe and permissions.')
        finally:
            if stop_flag.is_set():
                record['status'] = 'stopped'
            status = record['status']
            try:
                store.save_run(record)
            except Exception:
                status = 'failed'
                log('Scribe could not save the run history.')
            finally:
                on_event('done', {'status': status})
        return status
