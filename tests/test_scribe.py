import asyncio
import os
import time
from io import BytesIO
from threading import Event, Thread

import httpx
import pytest
from PIL import Image

import ai
import app
import capture
import replay
import store
from models import Recipe, Settings, Step, Variable, validate_recipe
from vision import dhash, hamming, scale_point


@pytest.fixture(autouse=True)
def local(tmp_path, monkeypatch):
    monkeypatch.setattr(store, 'ROOT', tmp_path)


def image(half=False):
    pic = Image.new('RGB', (144, 80), 'white')
    if half:
        pic.paste('black', (72, 0, 144, 80))
    buf = BytesIO()
    pic.save(buf, 'JPEG')
    return buf.getvalue()


def test_dhash():
    assert dhash(image()) == 0
    assert dhash(image(True)) != 0


def test_hamming():
    assert hamming(15, 15) == 0
    assert hamming(15, 8) == 3


def test_scale_point():
    assert scale_point(721, 65, 1440, 900, 2880, 1800) == (1442, 130)
    assert scale_point(21, 37, 100, 100, 120, 120) == (25, 44)


def test_substitute():
    assert replay.substitute('{{a}}/{{b}}/{{a}}', {'a': 'α', 'b': 'b'}) == 'α/b/α'
    with pytest.raises(ValueError, match='^Missing value for name$'):
        replay.substitute('{{name}}', {})


def valid():
    return Recipe(name='Save file', variables=[Variable(name='name', label='File name', secret=True)],
                  steps=[Step(action={'type': 'type', 'text': '{{name}}'})])


def test_validate_recipe():
    r = valid()
    assert validate_recipe(r.model_dump()) == r


@pytest.mark.parametrize('problem', ['missing', 'empty', 'action', 'variable', 'coordinate'])
def test_invalid(problem):
    data = valid().model_dump()
    if problem == 'missing':
        del data['steps']
    elif problem == 'empty':
        data['name'] = '  '
    elif problem == 'action':
        data['steps'][0]['action']['type'] = 'unknown'
    elif problem == 'coordinate':
        data['steps'][0]['action'] = {'type': 'click', 'x': 1}
    else:
        data['variables'] = []
    with pytest.raises(ValueError, match=r'\.$'):
        validate_recipe(data)


def test_capture(monkeypatch):
    monkeypatch.setattr(capture, '_frame', lambda: (image(), (144, 80)))
    rec = capture.Recorder()
    rec._recipe = Recipe(name='Sample')
    rec._running = True
    rec._latest = image()
    for c in 'sample':
        rec._add(0, type='type', text=c)
    rec._add(0, type='press', key='cmd+s')
    rec._add(0, type='click', x=1, y=2)
    rec._add(0, type='click', x=2, y=3)
    rec._add(0, type='scroll', clicks=-1)
    rec._add(0, type='scroll', clicks=-2)
    rec.pause(True)
    rec._add(1, type='type', text='private')
    assert rec.count == 4 and not list(store.ROOT.iterdir())
    rec.paused = False
    rec._tick()
    r = rec.stop()
    for step in r.steps:
        assert store.shot_path(r.id, step.before).is_file()
        assert store.shot_path(r.id, step.after).is_file()
    assert [s.action['type'] for s in r.steps] == ['type', 'press', 'doubleClick', 'scroll']
    assert r.steps[0].action['text'] == 'sample'
    assert r.steps[-1].action['clicks'] == -3


def test_permission(monkeypatch):
    def denied():
        raise PermissionError(capture.SCREEN_ERROR)
    monkeypatch.setattr(capture, '_frame', denied)
    rec = capture.Recorder()
    rec.start('Sample')
    assert rec.error == capture.SCREEN_ERROR
    assert not rec.stop().steps


def test_fallback_and_settings(monkeypatch):
    store.save_settings(Settings(apiKey='test'))
    assert os.stat(store.ROOT / 'settings.json').st_mode & 0o777 == 0o600
    r = Recipe(name='Offline', steps=[Step(action={'type': 'click', 'x': 412, 'y': 208},
                                          before='a_before.jpg', after='a_after.jpg')])
    path = store.shot_path(r.id, 'a_before.jpg')
    path.parent.mkdir(parents=True)
    path.write_bytes(image())
    path.with_name('a_after.jpg').write_bytes(image(True))
    def offline(*args, **kwargs):
        raise ai.AIError('Offline.')
    monkeypatch.setattr(ai, 'chat', offline)
    assert app.annotate_recipe(r)['ai'] is False
    assert store.load_recipe(r.id).steps[0].description == 'Click at 412, 208'
    store.delete_recipe(r.id)
    assert not path.exists() and not store.list_recipes()


@pytest.mark.parametrize('decision,expected', [('continue', 'success'), ('skip', 'success'), ('stop', 'stopped')])
def test_mismatch(monkeypatch, decision, expected):
    r = valid()
    step = r.steps[0]
    step.before = step.id + '_before.jpg'
    step.expectBefore = dhash(image())
    store.save_recipe(r)
    path = store.shot_path(r.id, step.before)
    path.parent.mkdir(parents=True)
    path.write_bytes(image())
    monkeypatch.setattr(capture, 'take_shot', lambda buf: buf.write(image(True)))
    typed = []
    monkeypatch.setattr(replay, '_act', lambda a, values, flag: typed.append(replay.substitute(a['text'], values)))
    player = replay.Replayer(0)
    def on_event(kind, data):
        if kind == 'mismatch':
            assert player.shot(step.id, 'now') != player.shot(step.id, 'expect')
            player.control(decision)
    assert player.run(r.id, {'name': 'new-file'}, on_event, Event()) == expected
    assert typed == (['new-file'] if decision == 'continue' else [])
    run = store.list_runs()[0]
    assert run['values'] == {'name': '***'} and 'new-file' not in str(run)
    assert run['status'] == expected


def test_stop_during_wait_is_fast(monkeypatch):
    r = valid()
    r.steps = [Step(action={'type': 'wait', 'ms': 30000})]
    store.save_recipe(r)
    flag = Event()
    results = []
    player = replay.Replayer()
    thread = Thread(target=lambda: results.append(player.run(r.id, {'name': 'x'}, lambda *_: None, flag)))
    thread.start()
    time.sleep(.12)
    started = time.monotonic()
    flag.set()
    thread.join(1.5)
    assert not thread.is_alive()
    assert time.monotonic() - started < 1
    assert results == ['stopped'] and store.list_runs()[0]['status'] == 'stopped'


def test_browser_detection_never_hides_host():
    class Fake:
        def __init__(self, name, bundle):
            self._name, self._bundle = name, bundle
        def localizedName(self):
            return self._name
        def bundleIdentifier(self):
            return self._bundle
    assert app.is_browser(Fake('Safari', 'com.apple.Safari'))
    assert app.is_browser(Fake('Google Chrome', 'com.google.Chrome'))
    assert not app.is_browser(Fake('Freebuff', 'com.freebuff.desktop'))
    assert not app.is_browser(Fake('TextEdit', 'com.apple.TextEdit'))
    assert not app.is_browser(None)


def request(method, path, **kwargs):
    async def go():
        transport = httpx.ASGITransport(app=app.app)
        async with httpx.AsyncClient(transport=transport, base_url='http://testserver') as client:
            return await client.request(method, path, **kwargs)
    return asyncio.run(go())


def test_permission_route_is_plain_and_idle(monkeypatch):
    class Denied:
        error = ''
        paused = False
        def start(self, name):
            self.error = capture.SCREEN_ERROR
        def stop(self):
            return Recipe(name='Denied')

    old = dict(app.state)
    fake = Denied()
    monkeypatch.setattr(app, 'recorder', fake)
    monkeypatch.setattr(app, 'ensure_hotkeys', lambda: None)
    monkeypatch.setattr(app, 'yield_focus', lambda: True)
    try:
        response = request('POST', '/api/record/start', json={'name': 'No permission', 'focus': True})
        assert response.status_code == 400
        assert response.json()['detail'] == capture.SCREEN_ERROR
        assert app.state['mode'] == 'idle' and app.state['error'] == capture.SCREEN_ERROR
        assert request('GET', '/api/run/state').json()['error'] == capture.SCREEN_ERROR
    finally:
        app.state.clear()
        app.state.update(old)


def test_cross_origin_request_is_rejected():
    assert request('POST', '/api/settings/folder', headers={'Origin': 'https://example.com'}).status_code == 403
    assert request('GET', '/api/settings', headers={'Sec-Fetch-Site': 'cross-site'}).status_code == 403


def test_ascii_typing_sends_every_character(monkeypatch):
    typed = []
    monkeypatch.setattr(replay, '_tap_ascii', lambda char, flag: typed.append(char) or True)
    flag = Event()
    replay._act({'type': 'type', 'text': 'beta'}, {}, flag)
    assert ''.join(typed) == 'beta'
    typed.clear()
    replay._act({'type': 'type', 'text': '{{word}}'}, {'word': 'alpha'}, Event())
    assert ''.join(typed) == 'alpha'
    typed.clear()
    flag.set()
    replay._act({'type': 'type', 'text': 'beta'}, {}, flag)
    assert typed == []
    assert replay._split_combo('cmd+shift+p') == (['cmd', 'shift'], 'p')
    assert replay._split_combo('cmd++') == (['cmd'], '+')
    assert replay._split_combo('f9') == ([], 'f9')


def test_non_local_http_ai_endpoint_is_rejected():
    with pytest.raises(ai.AIError, match='HTTPS'):
        ai.chat({'baseUrl': 'http://example.com/v1', 'model': 'vision'}, [])


def test_ai_deadline_covers_format_retry(monkeypatch):
    clock = [100.0]
    monkeypatch.setattr(ai, 'monotonic', lambda: clock[0])
    calls = []

    class FakeResponse:
        status_code = 400
        text = 'response_format is not supported'
        is_success = False

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, json=None, timeout=None):
            calls.append(timeout)
            clock[0] += 1.0
            return FakeResponse()

    monkeypatch.setattr(ai.httpx, 'Client', FakeClient)
    with pytest.raises(ai.AIError, match='in time'):
        ai.chat({'baseUrl': 'http://localhost:11434/v1', 'model': 'vision'},
                [], deadline=100.5)
    assert len(calls) == 1
    assert calls[0] <= 0.5


def test_stop_is_prompt_and_slow_ai_can_be_cancelled(monkeypatch):
    release = Event()
    started = Event()

    def slow_chat(*args, **kwargs):
        started.set()
        release.wait(2)
        return '{"description":"AI description"}'

    monkeypatch.setattr(ai, 'chat', slow_chat)
    r = Recipe(name='Slow AI', steps=[Step(action={'type': 'type', 'text': 'alpha'})])
    step = r.steps[0]
    step.before = step.after = 'a.jpg'
    path = store.shot_path(r.id, 'a.jpg')
    path.parent.mkdir(parents=True)
    path.write_bytes(image())

    class FakeRecorder:
        error = ''
        paused = False

        def stop(self):
            return r

    old_state = dict(app.state)
    old_job = app.annotate_job
    monkeypatch.setattr(app, 'recorder', FakeRecorder())
    monkeypatch.setattr(app, 'restore_dashboard', lambda: None)
    try:
        app.state.clear()
        app.state.update(mode='recording', error='', draft=None, message='', log=[], mismatch=None)
        started_at = time.monotonic()
        result = app.stop_record()
        assert time.monotonic() - started_at < .5
        assert result['id'] == r.id
        assert started.wait(1)
        thread = app.annotate_job['thread']
        assert app.state['mode'] == 'annotating'
        assert store.load_recipe(r.id).steps[0].description == 'Type text'
        assert app.cancel_annotation()['ok'] is True
        assert app.state['mode'] == 'idle' and app.state['draft'] == r.id
        release.set()
        thread.join(1)
        assert not thread.is_alive()
        assert app.state['mode'] == 'idle'
        assert store.load_recipe(r.id).steps[0].description == 'Type text'
    finally:
        release.set()
        app.state.clear()
        app.state.update(old_state)
        app.annotate_job = old_job


def test_paused_pending_step_never_uses_paused_frame():
    clean, private = image(), image(True)
    rec = capture.Recorder()
    rec._recipe = Recipe(name='Private test')
    rec._running = True
    rec._latest = clean
    rec._add(0, type='click', x=10, y=29)
    rec.pause(True)
    # Pause freezes the pending after shot before listeners and capture resume.
    assert rec._pending[0].after == clean
    assert rec._pending[0].after != private
    assert rec._latest is None
