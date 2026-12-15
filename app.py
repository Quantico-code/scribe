import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if __name__ == '__main__' and sys.argv[1:] == ['selftest']:
    import pytest
    raise SystemExit(pytest.main([str(HERE / 'tests'), '-q']))

import subprocess
import time
import webbrowser
from datetime import datetime
from threading import Event, Lock, RLock, Thread
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import ai
import capture
import store
from models import Settings, validate_recipe
from replay import Replayer
from vision import make_thumb

URL = 'http://127.0.0.1:8765'
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
lock = RLock()
state = dict(mode='idle', error='', draft=None, message='', log=[], mismatch=None)
recorder = capture.Recorder()
player = None
stop_flag = Event()
hotkeys = None
hidden_browser = None
annotate_job = None
toggle_lock = Lock()
BROWSER_BUNDLES = {
    'com.apple.Safari', 'com.apple.SafariTechnologyPreview', 'com.google.Chrome',
    'com.google.Chrome.canary', 'com.google.Chrome.beta', 'com.google.Chrome.dev',
    'org.chromium.Chromium', 'org.mozilla.firefox', 'org.mozilla.firefoxdeveloperedition',
    'com.microsoft.edgemac', 'com.microsoft.edgemac.Beta', 'com.microsoft.edgemac.Dev',
    'com.brave.Browser', 'com.brave.Browser.beta', 'com.brave.Browser.nightly',
    'company.thebrowser.Browser', 'com.operasoftware.Opera', 'com.vivaldi.Vivaldi',
    'com.kagi.kagimacOS',
}
BROWSER_NAMES = {
    'safari', 'safari technology preview', 'google chrome', 'google chrome canary',
    'google chrome beta', 'google chrome dev', 'chromium', 'firefox', 'firefox developer edition',
    'microsoft edge', 'microsoft edge beta', 'microsoft edge dev', 'brave browser',
    'brave browser beta', 'brave browser nightly', 'arc', 'opera', 'vivaldi', 'orion',
}


@app.middleware('http')
async def local_only(request: Request, call_next):
    # Reject foreign browser requests, including forms and rebound hostnames.
    headers = request.headers
    if (request.url.hostname not in ('127.0.0.1', 'localhost', 'testserver') or
            headers.get('origin') not in (None, 'http://' + request.url.netloc) or
            headers.get('sec-fetch-site') not in (None, 'same-origin', 'none')):
        return Response(status_code=403)
    result = await call_next(request)
    result.headers['Cache-Control'] = 'no-store'
    result.headers['Content-Security-Policy'] = "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
    return result


@app.exception_handler(ValueError)
@app.exception_handler(ai.AIError)
@app.exception_handler(OSError)
async def plain_error(request, exc):
    if isinstance(exc, FileNotFoundError):
        return JSONResponse({'detail': 'The requested file was not found.'}, 404)
    return JSONResponse({'detail': str(exc)}, 400)


def idle():
    if state['mode'] != 'idle':
        raise HTTPException(409, 'Finish the current task first.')


def is_browser(app):
    """Return True for a Mac browser window, never for the Freebuff host app."""
    if not app:
        return False
    bundle = (app.bundleIdentifier() or '').strip()
    name = (app.localizedName() or '').strip().lower()
    return bundle in BROWSER_BUNDLES or name in BROWSER_NAMES


def _hide_message(name, visible):
    command = 'true' if visible else 'false'
    escaped = str(name).replace('\\', '\\\\').replace('"', '\\"')
    return (f'tell application "System Events" to set visible of process '
            f'"{escaped}" to {command}')


def yield_focus():
    global hidden_browser
    if sys.platform != 'darwin':
        return False
    try:
        front = capture.frontmost_app()
        if not is_browser(front):
            return False
        bundle = front.bundleIdentifier()
        pid = front.processIdentifier()
        if not bundle:
            return False
        name = str(front.localizedName() or '')
        hidden = False
        # NSRunningApplication.hide() is native. Its return value can be False
        # on current macOS even when the app does hide, so check isHidden().
        try:
            if not front.isHidden():
                front.hide()
            for _ in range(8):
                if front.isHidden():
                    hidden = True
                    break
                time.sleep(.05)
        except Exception:
            pass
        if not hidden:
            # Fallback: send the standard Hide shortcut with explicit flags.
            try:
                import Quartz

                def key(code, down, flags=0):
                    event = Quartz.CGEventCreateKeyboardEvent(None, code, down)
                    Quartz.CGEventSetFlags(event, flags)
                    Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)

                command = Quartz.kCGEventFlagMaskCommand
                try:
                    key(55, True, command)
                    time.sleep(.04)
                    key(4, True, command)
                    time.sleep(.04)
                    key(4, False, command)
                    time.sleep(.04)
                finally:
                    key(55, False, 0)
                for _ in range(8):
                    time.sleep(.05)
                    if front.isHidden():
                        hidden = True
                        break
            except Exception:
                pass
        if not hidden:
            # Last fallback when native calls and synthetic keys are blocked.
            try:
                result = subprocess.run([
                    '/usr/bin/osascript', '-e', _hide_message(name, False),
                ], timeout=3, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                hidden = result.returncode == 0 and bool(front.isHidden())
            except (OSError, subprocess.SubprocessError):
                hidden = False
        if hidden:
            hidden_browser = (bundle, int(pid), name)
            return True
    except Exception:
        pass
    return False


def _running_app(bundle, pid=None):
    from AppKit import NSRunningApplication, NSWorkspace
    for _ in range(4):
        apps = list(NSRunningApplication.runningApplicationsWithBundleIdentifier_(bundle) or [])
        if not apps:
            apps = [a for a in (NSWorkspace.sharedWorkspace().runningApplications() or [])
                    if a.bundleIdentifier() == bundle]
        if apps:
            if pid is not None:
                for candidate in apps:
                    if candidate.processIdentifier() == pid:
                        return candidate
            return apps[0]
        time.sleep(.08)
    return None


def restore_dashboard():
    global hidden_browser
    if hidden_browser is None or sys.platform != 'darwin':
        hidden_browser = None
        return
    target, hidden_browser = hidden_browser, None
    try:
        bundle, pid, name = target
    except (TypeError, ValueError):
        bundle, pid, name = target, None, ''
    app = None
    try:
        app = _running_app(bundle, pid)
        if app is not None:
            # unhide() can return False on current macOS and still work.
            if app.isHidden():
                try:
                    app.unhide()
                except Exception:
                    pass
                for _ in range(12):
                    if not app.isHidden():
                        break
                    time.sleep(.04)
            # 3 = activate all windows + ignore other apps.
            try:
                app.activateWithOptions_(3)
            except Exception:
                pass
            for _ in range(12):
                if app.isActive() and not app.isHidden():
                    break
                time.sleep(.04)
        if app is None or app.isHidden() or not app.isActive():
            escaped = str(name).replace('\\', '\\\\').replace('"', '\\"')
            try:
                if app is None or app.isHidden():
                    subprocess.run(['/usr/bin/osascript', '-e', _hide_message(name, True)],
                                   timeout=3, check=False,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if app is None or not app.isActive():
                    subprocess.run([
                        '/usr/bin/osascript', '-e',
                        f'tell application "System Events" to set frontmost of process "{escaped}" to true',
                    ], timeout=3, check=False,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except (OSError, subprocess.SubprocessError):
                pass
            refreshed = _running_app(bundle, pid)
            if refreshed is not None:
                app = refreshed
        if app is None or app.isHidden() or not app.isActive():
            # LaunchServices fallback. This can be slow, so poll briefly.
            try:
                subprocess.run(['/usr/bin/open', '-b', bundle], check=False, timeout=3,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except (OSError, subprocess.SubprocessError):
                pass
            for _ in range(12):
                time.sleep(.05)
                refreshed = _running_app(bundle, pid)
                if refreshed is not None and not refreshed.isHidden() and refreshed.isActive():
                    break
    except Exception:
        pass


@app.get('/api/setup')
def setup():
    return {**capture.check_permissions(), 'home': str(store.ROOT),
            'paths': {name: str(store.ROOT / name) for name in ('recipes', 'shots', 'runs')}}


@app.get('/api/recipes')
def recipes():
    latest = {}
    for run in store.list_runs(None):
        latest.setdefault(run['recipeId'], run['status'])
    return [dict(id=r.id, name=r.name, appHint=r.appHint, stepCount=len(r.steps),
                 lastRun=latest.get(r.id)) for r in store.list_recipes()]


@app.get('/api/recipes/{rid}')
def recipe(rid: str):
    return store.load_recipe(rid)


@app.put('/api/recipes/{rid}')
def save(rid: str, data: dict):
    with lock:
        idle()
        r = validate_recipe(data)
        if r.id != rid:
            raise ValueError('Use the recipe ID from the URL.')
        for step in r.steps:
            if step.before:
                # Recover the full 64 bits after a JavaScript number round trip.
                path = store.shot_path(rid, step.before)
                if path.is_file():
                    step.expectBefore = capture.dhash(path.read_bytes())
        store.save_recipe(r)
        return r


@app.delete('/api/recipes/{rid}')
def delete(rid: str):
    with lock:
        idle()
        store.delete_recipe(rid)
        if state['draft'] == rid:
            state.update(draft=None)
        return {'ok': True}


@app.get('/api/thumb/{rid}/{name}')
def thumb(rid: str, name: str):
    return Response(make_thumb(store.shot_path(rid, name)), media_type='image/jpeg')


class Start(BaseModel):
    name: str
    focus: bool = False


class Pause(BaseModel):
    paused: bool
    focus: bool = False


class Target(BaseModel):
    recipeId: str


def annotate_recipe(r, cancel=None, deadline=None):
    comments, variables, changes = ai.annotate_steps(
        r.name, r.appHint, r.steps, store.settings().model_dump(), recipe_id=r.id,
        cancel=cancel, deadline=deadline)
    if cancel is not None and cancel.is_set():
        raise ai.Cancelled()
    used = {v.name for v in r.variables}
    for v in variables:
        old = v.name
        n = 2
        while v.name in used:
            v.name = f'{old}_{n}'
            n += 1
        used.add(v.name)
        if old != v.name:
            for sid, text in changes.items():
                changes[sid] = text.replace('{{'+old+'}}', '{{'+v.name+'}}')
        r.variables.append(v)
    for step in r.steps:
        step.description = comments[step.id]
        if step.id in changes:
            step.action['text'] = changes[step.id]
    store.save_recipe(r)
    message = 'AI could not describe every step. Scribe saved simple descriptions instead.' if comments.failed else ''
    return dict(r.model_dump(), ai=not comments.failed, message=message)


def _annotation_worker(job):
    global annotate_job
    recipe_id = job['recipe_id']
    cancel = job['cancel']
    result, error = None, ''
    try:
        recipe = store.load_recipe(recipe_id)
        result = annotate_recipe(recipe, cancel=cancel, deadline=time.monotonic() + 30)
    except ai.Cancelled:
        return
    except Exception:
        error = 'AI could not describe every step. Scribe saved simple descriptions instead.'
    with lock:
        if cancel.is_set() or annotate_job is not job:
            return
        annotate_job = None
        state.update(mode='idle', draft=recipe_id, error='',
                     message=error or (result['message'] if result else ''))


def start_annotation(recipe_id):
    global annotate_job
    cancel = Event()
    job = {'recipe_id': recipe_id, 'cancel': cancel}
    annotate_job = job
    job['thread'] = Thread(target=_annotation_worker, args=(job,), daemon=True)
    job['thread'].start()


@app.post('/api/annotate/cancel')
def cancel_annotation():
    global annotate_job
    with lock:
        if state['mode'] != 'annotating' or annotate_job is None:
            raise ValueError('No AI descriptions are running.')
        job, annotate_job = annotate_job, None
        job['cancel'].set()
        state.update(mode='idle', draft=job['recipe_id'], message='', mismatch=None)
        return {'ok': True, 'draft': job['recipe_id']}


@app.post('/api/annotate')
def annotate(body: Target):
    with lock:
        idle()
        r = store.load_recipe(body.recipeId)
        state.update(mode='annotating', name=r.name)
    try:
        return annotate_recipe(r, deadline=time.monotonic() + 30)
    finally:
        with lock:
            state.update(mode='idle')


def recording_error():
    with lock:
        if state['mode'] == 'recording' and recorder.error:
            r = recorder.stop()
            state.update(mode='idle', error=recorder.error)
            restore_dashboard()
            if r.steps:
                for step in r.steps:
                    step.description = ai.fallback(step.action)
                store.save_recipe(r)
                state.update(draft=r.id)


recorder.on_error = recording_error


@app.post('/api/record/start')
def start(body: Start):
    with lock:
        idle()
        state['error'] = ''
        name = body.name.strip()
        if not name:
            raise ValueError('Enter a task name.')
        if sys.platform == 'darwin':
            import Quartz
            if not Quartz.CGPreflightScreenCaptureAccess():
                raise PermissionError(capture.SCREEN_ERROR)
        ensure_hotkeys()
        if body.focus:
            yield_focus()
        try:
            recorder.start(name)
        except Exception:
            restore_dashboard()
            raise
        state.update(mode='recording', name=name, started=time.monotonic(), pausedTime=0,
                     draft=None, message='', error='', status=None, log=[])
        if recorder.error:
            recording_error()
            raise PermissionError(recorder.error)
        return {'ok': True}


@app.post('/api/record/pause')
def pause(body: Pause):
    with lock:
        if state['mode'] != 'recording':
            if body.paused and state['mode'] == 'annotating':
                return {'paused': True}
            raise ValueError('Start a recording first.')
        if not body.paused and body.focus:
            yield_focus()
        if recorder.paused != body.paused:
            recorder.pause(body.paused)
            if body.paused:
                state['pauseStart'] = time.monotonic()
            else:
                state['pausedTime'] += time.monotonic() - state['pauseStart']
        return {'paused': recorder.paused}


@app.post('/api/record/stop')
def stop_record():
    with lock:
        if state['mode'] != 'recording':
            raise ValueError('Start a recording first.')
        state.update(mode='annotating')
    draft = None
    saved = False
    result = None
    try:
        draft = recorder.stop()
        restore_dashboard()
        for step in draft.steps:
            step.description = ai.fallback(step.action)
        store.save_recipe(draft)
        saved = True
        result = dict(draft.model_dump(), ai=False, message='')
        return result
    finally:
        with lock:
            if saved and draft.steps:
                state.update(draft=None, name=draft.name, message='', error=recorder.error)
                start_annotation(draft.id)
            else:
                state.update(mode='idle', draft=draft.id if saved else None,
                             message='', error=recorder.error)


class Run(Target):
    values: dict[str, str]
    tolerance: int | None = Field(None, ge=0, le=24)
    focus: bool = False


class Control(BaseModel):
    action: Literal['continue', 'skip', 'stop']
    focus: bool = False


def event(kind, data):
    with lock:
        if kind == 'done':
            state.update(mode='idle', status=data['status'], mismatch=None)
            restore_dashboard()
        elif kind == 'log':
            state['log'].append(data['message'])
        elif kind == 'mismatch':
            state.update(mismatch=data)
            restore_dashboard()
        elif kind == 'progress':
            state.update(**data, mismatch=None)


@app.post('/api/run/start')
def run(body: Run):
    global player, stop_flag
    with lock:
        idle()
        r = validate_recipe(store.load_recipe(body.recipeId).model_dump())
        for var in r.variables:
            if var.name not in body.values or (var.secret and not body.values[var.name]):
                raise ValueError(f'Missing value for {var.name}')
        if body.focus:
            ensure_hotkeys()
            yield_focus()
        player = Replayer(body.tolerance if body.tolerance is not None else store.settings().tolerance)
        stop_flag = Event()
        state.update(mode='running', name=r.name, step=0, total=len(r.steps), log=[],
                     mismatch=None, status=None, runId=player.run_id, error='', draft=None, message='')
        Thread(target=player.run, args=(r.id, body.values, event, stop_flag)).start()
        return {'runId': player.run_id}


@app.post('/api/run/control')
def control(body: Control):
    if body.action == 'stop':
        stop_flag.set()
    with lock:
        if state['mode'] == 'running':
            if body.focus and body.action != 'stop':
                yield_focus()
            player.control(body.action)
            state.update(mismatch=None)
        return {'ok': True}


@app.get('/api/run/state')
def poll():
    with lock:
        data = dict(state, log=state['log'].copy())
        if state['mode'] == 'recording':
            now = state['pauseStart'] if recorder.paused else time.monotonic()
            data.update(paused=recorder.paused, count=recorder.count,
                        seconds=int(now - state['started'] - state['pausedTime']))
        return data


@app.get('/api/shot/{run_id}/{step_id}')
def shot(run_id: str, step_id: str, which: Literal['now', 'expect']):
    with lock:
        try:
            if not player or run_id != player.run_id:
                raise KeyError
            return Response(player.shot(step_id, which), media_type='image/jpeg')
        except KeyError:
            raise HTTPException(404, 'This comparison is not available.') from None


@app.get('/api/runs')
def history():
    return store.list_runs()


@app.get('/api/settings')
def settings():
    return store.settings()


@app.put('/api/settings')
def update(body: Settings):
    store.save_settings(body)
    return body


@app.post('/api/settings/test')
def test_ai(body: Settings | None = None):
    return ai.test_connection((body or store.settings()).model_dump())


@app.get('/api/settings/models')
def models():
    return ai.list_models(store.settings().model_dump())


@app.post('/api/settings/models')
def preview_models(body: Settings):
    return ai.list_models(body.model_dump())


@app.post('/api/settings/folder')
def folder():
    store.ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', str(store.ROOT)])
    return {'ok': True}


app.mount('/', StaticFiles(directory=HERE / 'static', html=True), name='dashboard')


def toggle_record():
    if not toggle_lock.acquire(blocking=False):
        return
    try:
        if state['mode'] == 'recording':
            stop_record()
        elif state['mode'] == 'annotating' and annotate_job is not None:
            cancel_annotation()
        elif state['mode'] == 'idle':
            start(Start(name=datetime.now().strftime('Task %b %d, %H:%M'), focus=True))
    except HTTPException as exc:
        state['error'] = str(exc.detail)
    except (ValueError, OSError) as exc:
        state['error'] = str(exc)
    finally:
        toggle_lock.release()


def ensure_hotkeys():
    global hotkeys
    if hotkeys is not None and hotkeys.running:
        return
    try:
        hotkeys = capture.start_hotkeys(toggle_record,
            lambda: pause(Pause(paused=not recorder.paused)) if state['mode'] == 'recording' else None,
            lambda: stop_flag.set())
    except Exception:
        raise PermissionError(capture.ACCESS_ERROR) from None


if __name__ == '__main__':
    import uvicorn
    try:
        ensure_hotkeys()
    except PermissionError:
        state['error'] = capture.ACCESS_ERROR
    server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=8765, access_log=False))

    def open_dashboard():
        while not server.started and not server.should_exit:
            time.sleep(.05)
        if server.started:
            webbrowser.open(URL)

    Thread(target=open_dashboard, daemon=True).start()
    try:
        server.run()
    finally:
        stop_flag.set()
        if hotkeys:
            hotkeys.stop()
        if state['mode'] == 'recording':
            store.save_recipe(recorder.stop())
        restore_dashboard()
