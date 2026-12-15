"""Screen and input capture for an explicit Scribe recording session."""

from collections import deque
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import sys
from threading import Event, RLock, Thread
from time import monotonic

from PIL import Image

from models import Recipe, Step
from store import shot_path
from vision import dhash


SCREEN_ERROR = (
    'Screen Recording is off for Terminal or Python. Open System Settings > '
    'Privacy & Security > Screen Recording and turn it on.'
)
ACCESS_ERROR = (
    'Open System Settings > Privacy & Security > Accessibility and turn it on '
    'for Terminal or Python.'
)


def _grab(probe=False):
    # macOS can return just the wallpaper instead of reporting access denied.
    try:
        import mss
        if sys.platform == 'darwin':
            import Quartz
            if not Quartz.CGPreflightScreenCaptureAccess():
                raise PermissionError(SCREEN_ERROR)
        with mss.mss() as screen:
            monitor = screen.monitors[1]
            if probe:
                return screen.grab((0, 0, 1, 1)), (1, 1)
            # Keep points, not Retina backing pixels, for pynput/pyautogui.
            return screen.grab(monitor), (monitor['width'], monitor['height'])
    except Exception as exc:
        raise PermissionError(SCREEN_ERROR) from exc


def _frame():
    pixels, size = _grab()
    image = Image.frombytes('RGB', pixels.size, pixels.bgra, 'raw', 'BGRX')
    if image.width > 1440:
        image = image.resize((1440, max(1, round(1440 * image.height / image.width))),
                             Image.Resampling.BILINEAR)
    buf = BytesIO()
    image.save(buf, 'JPEG', quality=70)
    return buf.getvalue(), size


def take_shot(path):
    data, size = _frame()
    if hasattr(path, 'write'):
        path.write(data)
        return size
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return size


def _listen(listener):
    listener.start()
    listener.wait()
    if not listener.running or not getattr(listener, 'IS_TRUSTED', True):
        listener.stop()
        raise PermissionError(ACCESS_ERROR)
    return listener


def check_permissions():
    notes = []
    try:
        _grab(probe=True)
        screen = True
    except PermissionError:
        screen = False
        notes.append(SCREEN_ERROR)
    try:
        from pynput import keyboard
        _listen(keyboard.Listener()).stop()
        access = True
    except Exception:
        access = False
        notes.append(ACCESS_ERROR)
    return {'screen': screen, 'access': access, 'notes': ' '.join(notes)}


_MODS = ('cmd', 'ctrl', 'alt', 'shift')
_SPECIAL = {'enter', 'tab', 'esc', 'backspace', 'up', 'down', 'left', 'right'}


def _modifier(key):
    return getattr(key, 'name', '').split('_')[0]


def _shortcut(key, mods):
    name = getattr(key, 'name', '')
    if name in ('f9', 'f12'):
        return name
    if {'cmd', 'shift'} <= mods:
        char = (getattr(key, 'char', '') or '').lower()
        if char == 'p':
            return 'pause'
        if char in ('.', '>'):
            return 'f12'
    return None


def start_hotkeys(toggle_record, toggle_pause, stop_run):
    """Only track modifiers and shortcut keys, including outside a recording."""
    from pynput import keyboard
    callbacks = {'f9': toggle_record, 'pause': toggle_pause, 'f12': stop_run}
    mods = set()
    held = set()

    def press(key):
        mod = _modifier(key)
        if mod in _MODS:
            mods.add(mod)
            return
        action = _shortcut(key, mods)
        if action and action not in held:
            held.add(action)
            Thread(target=callbacks[action], daemon=True).start()

    def release(key):
        mod = _modifier(key)
        mods.discard(mod)
        held.discard(getattr(key, 'name', ''))
        # The shifted character can differ on key up.
        char = getattr(key, 'char', None)
        if char in ('p', 'P'):
            held.discard('pause')
        elif char in ('.', '>'):
            held.discard('f12')

    return _listen(keyboard.Listener(on_press=press, on_release=release))


def frontmost_app():
    """Find the frontmost app from the window server, with NSWorkspace fallback."""
    try:
        import Quartz
        from AppKit import NSWorkspace
        windows = Quartz.CGWindowListCopyWindowInfo(
            Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements,
            Quartz.kCGNullWindowID)
        running = NSWorkspace.sharedWorkspace().runningApplications() or []
        for window in windows:
            if window.get(Quartz.kCGWindowLayer) != 0:
                continue
            pid = window.get(Quartz.kCGWindowOwnerPID)
            for candidate in running:
                if pid is not None and candidate.processIdentifier() == pid:
                    return candidate
    except Exception:
        pass
    try:
        from AppKit import NSWorkspace
        return NSWorkspace.sharedWorkspace().frontmostApplication()
    except Exception:
        return None


def _dashboard_at(x, y):
    """Best effort: exclude clicks in a frontmost browser tab named Scribe."""
    if sys.platform != 'darwin':
        return False
    try:
        import Quartz as q
        windows = q.CGWindowListCopyWindowInfo(q.kCGWindowListOptionOnScreenOnly,
                                                 q.kCGNullWindowID)
        for window in windows:
            if window.get(q.kCGWindowLayer) != 0:
                continue
            box = window[q.kCGWindowBounds]
            if (box['X'] <= x < box['X'] + box['Width'] and
                    box['Y'] <= y < box['Y'] + box['Height']):
                title = (window.get(q.kCGWindowName) or '').lower()
                return title == 'scribe' or title.startswith('scribe ')
    except Exception:
        # Some browsers do not expose tab titles to the window server.
        return False
    return False


@dataclass
class _Pending:
    step: Step
    before: bytes
    last: float
    after: bytes | None = None

    def merge(self, action, now):
        old = self.step.action
        kind = action['type']
        if self.after is not None or old['type'] != kind:
            return False
        gap = now - self.last
        if kind == 'type' and gap < .8:
            old['text'] += action['text']
        elif kind == 'scroll' and gap <= .3:
            old['clicks'] += action['clicks']
        elif (kind == 'click' and gap <= .35 and
              abs(old['x'] - action['x']) <= 5 and abs(old['y'] - action['y']) <= 5):
            old['type'] = 'doubleClick'
        else:
            return False
        self.last = now
        return True


class Recorder:
    def __init__(self):
        self.paused = False
        self.error = ''
        self.on_error = None
        self._recipe = None
        self._running = False
        self._listeners = []
        self._worker = None
        self._pending = deque()
        self._latest = None
        self._generation = 0
        # Serialize pause with screen grabs and file writes. Input callbacks
        # only need the shorter queue lock, never the screen or disk lock.
        self._gate = RLock()
        self._events = RLock()
        self._wake = Event()

    @property
    def count(self):
        return len(self._recipe.steps) if self._recipe else 0

    def start(self, recipe_name):
        with self._gate:
            if self._running or (self._worker and self._worker.is_alive()):
                raise ValueError('A recording is already in progress.')
            self._recipe = Recipe(name=recipe_name)
            self._pending.clear()
            self._wake.clear()
            self.error = ''
            self.paused = False
            self._running = True
            self._resume()
            if self._running:
                front = frontmost_app()
                if front:
                    self._recipe.appHint = str(front.localizedName() or '')
                self._worker = Thread(target=self._capture, daemon=True)
                self._worker.start()

    def _resume(self):
        try:
            self._latest, _ = _frame()
        except PermissionError:
            self._fail(SCREEN_ERROR)
            return
        try:
            from pynput import keyboard, mouse
            generation = self._generation
            mods = set()

            def click(x, y, button, pressed):
                if pressed and button in (mouse.Button.left, mouse.Button.right):
                    if not _dashboard_at(x, y):
                        kind = 'click' if button == mouse.Button.left else 'rightClick'
                        self._add(generation, type=kind, x=round(x), y=round(y))

            def scroll(x, y, dx, dy):
                if dy:
                    self._add(generation, type='scroll', clicks=round(dy) or (1 if dy > 0 else -1))

            def release(key):
                mods.discard(_modifier(key))

            def press(key):
                mod = _modifier(key)
                if mod in _MODS:
                    mods.add(mod)
                    return
                if _shortcut(key, mods):
                    return
                name = getattr(key, 'name', '')
                char = ' ' if name == 'space' else getattr(key, 'char', None)
                if name in _SPECIAL:
                    value = name
                elif char and char.isprintable():
                    if not mods.intersection(('cmd', 'ctrl')):
                        self._add(generation, type='type', text=char)
                        return
                    value = 'space' if char == ' ' else char.lower()
                else:
                    return
                combo = [m for m in _MODS if m in mods] + [value]
                self._add(generation, type='press', key='+'.join(combo))

            self._listeners.append(_listen(mouse.Listener(on_click=click, on_scroll=scroll)))
            self._listeners.append(_listen(keyboard.Listener(on_press=press, on_release=release)))
            self.paused = False
        except Exception:
            self._fail(ACCESS_ERROR)

    def _add(self, generation, **action):
        with self._events:
            if not self._running or self.paused or generation != self._generation:
                return
            now = monotonic()
            if self._pending and self._pending[-1].merge(action, now):
                return
            step = Step(action=action)
            self._recipe.steps.append(step)
            self._pending.append(_Pending(step, self._latest, now))

    def _detach(self):
        with self._events:
            self._generation += 1
        for listener in self._listeners:
            listener.stop()
        self._listeners.clear()

    def pause(self, paused):
        with self._gate:
            if not self._running or self.paused == paused:
                return
            if paused:
                self.paused = True
                self._detach()
                # Do not use the first frame after resume to finish old steps.
                for item in self._pending:
                    item.after = item.after or self._latest
                self._latest = None
            else:
                self._resume()
            self._wake.set()

    def stop(self):
        with self._gate:
            if self._recipe is None:
                raise ValueError('Start a recording first.')
            self._running = False
            self._detach()
            self.paused = False
            self._wake.set()
            worker = self._worker
        if worker:
            worker.join()
        self._latest = None
        self._pending.clear()
        return self._recipe

    def _fail(self, message):
        self.error = message
        self._running = False
        self._detach()
        self._wake.set()
        if self.on_error:
            Thread(target=self.on_error, daemon=True).start()

    def _capture(self):
        while True:
            with self._gate:
                self._wake.clear()
                if self.error or (not self._running and not self._pending):
                    return
                try:
                    if not self.paused:
                        self._tick()
                except PermissionError as exc:
                    self._fail(str(exc))
                    return
                except Exception:
                    self._fail('Scribe could not save the screenshots. Check the data folder.')
                    return
                delay = None if self.paused else .09
            self._wake.wait(delay)

    def _tick(self):
        # Retain just the most recent pre-action sample, never a video. A
        # paused session can stop using frozen frames without one more grab.
        sampled = monotonic()
        if self._running or any(item.after is None for item in self._pending):
            frame, _ = _frame()
            with self._events:
                self._latest = frame
        while True:
            with self._events:
                if not self._pending:
                    return
                item = self._pending[0]
                if item.after is None:
                    settle = 0
                    if self._running and len(self._pending) == 1:
                        settle = {'type': .8, 'scroll': .3}.get(item.step.action['type'], 0)
                    if sampled < item.last + settle + .4:
                        return
                    item.after = self._latest
                self._pending.popleft()
            step = item.step
            before = f'{step.id}_before.jpg'
            after = f'{step.id}_after.jpg'
            path = shot_path(self._recipe.id, before)
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            path.write_bytes(item.before)
            shot_path(self._recipe.id, after).write_bytes(item.after)
            step.before, step.after = before, after
            step.expectBefore = dhash(item.before)
