"""Send one recorded action at a time to the selected vision model."""

import base64
import json
import re
from pathlib import Path
from time import monotonic

import httpx

from models import Variable


SYSTEM_PROMPT = "You see a before screenshot and an after screenshot of one user action in a desktop task, plus the raw action. Write one short imperative sentence in simple English that explains what the user did, mentioning what is visible on screen (for example 'Click the New Folder button' or 'Type the file name'). Do not invent actions that are not shown. If the typed text is a value that may change on each run (a name, email, address, date, number), suggest a variable: reply with the text replaced by {{variable_name}} where variable_name is a-z0-9_. If the typed text looks like a secret (mixed letters and digits, no spaces), suggest a secret variable. Reply only as JSON: {description, variable: {name, label, example, secret} | null, text: string | null}"


class AIError(Exception):
    """A message safe to show without exposing request or response data."""


class Cancelled(Exception):
    """The user cancelled AI descriptions before any result was saved."""


class Comments(dict[str, str]):
    def __init__(self):
        super().__init__()
        self.failed = 0


def _deadline_timeout(deadline, timeout):
    if deadline is None:
        return timeout
    remaining = deadline - monotonic()
    if remaining <= 0.05:
        raise AIError('The AI server did not respond in time.')
    return max(0.05, min(timeout, remaining))


def _request(settings, endpoint, payload=None, timeout=90, deadline=None):
    base = (settings.get('baseUrl') or '').strip().rstrip('/')
    try:
        url = httpx.URL(base)
        if (url.scheme not in ('http', 'https') or not url.host or url.userinfo
                or '?' in base or '#' in base or '\\' in base):
            raise AIError('Enter an HTTP or HTTPS base URL without credentials or a query.')
        local = (url.host or '').lower() in ('localhost', '127.0.0.1', '::1')
        if url.scheme == 'http' and not local:
            raise AIError('Use HTTPS for a non-local AI endpoint.')
        headers = {}
        key = settings.get('apiKey')
        if key:
            headers['Authorization'] = f'Bearer {key}'
        with httpx.Client(timeout=timeout, trust_env=False, follow_redirects=False,
                          headers=headers) as client:
            if payload is None:
                response = client.get(f'{base}/{endpoint}',
                                      timeout=_deadline_timeout(deadline, timeout))
            else:
                response = client.post(f'{base}/{endpoint}', json=payload,
                                       timeout=_deadline_timeout(deadline, timeout))
                if ('response_format' in payload and response.status_code in (400, 422, 501)
                        and re.search(r'response[ _-]?format|json[ _-]?(object|mode)',
                                      response.text, re.I)):
                    payload.pop('response_format')
                    response = client.post(f'{base}/{endpoint}', json=payload,
                                           timeout=_deadline_timeout(deadline, timeout))
        if not response.is_success:
            raise AIError(f'The AI server returned HTTP {response.status_code}; check the URL, model and API key.')
        return response.json()
    except httpx.TimeoutException:
        raise AIError('The AI server did not respond in time.') from None
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, OSError, OverflowError):
        raise AIError('Check the AI base URL and make sure the server is running and returns JSON.') from None


def chat(settings, messages, json_mode=True, timeout=90, deadline=None) -> str:
    model = (settings.get('model') or '').strip()
    if not model:
        raise AIError('Choose an AI model in Settings.')
    payload = {'model': model, 'messages': messages}
    if json_mode:
        payload['response_format'] = {'type': 'json_object'}
    result = _request(settings, 'chat/completions', payload, timeout=timeout, deadline=deadline)
    try:
        content = result['choices'][0]['message']['content']
        if isinstance(content, str) and content.strip():
            return content.strip()
    except (TypeError, KeyError, IndexError):
        pass
    raise AIError('The AI server did not return a text reply.')


def test_connection(settings) -> dict:
    try:
        chat(settings, [{'role': 'user', 'content': 'Reply with OK.'}], json_mode=False)
        return {'ok': True, 'message': 'The model replied.'}
    except AIError as exc:
        return {'ok': False, 'message': str(exc)}


def list_models(settings) -> list[str]:
    result = _request(settings, 'models')
    if not isinstance(result, dict) or not isinstance(result.get('data'), list):
        raise AIError('The AI server did not return a model list.')
    return [item['id'] for item in result['data'] if isinstance(item, dict)
            and isinstance(item.get('id'), str) and item['id']]


def fallback(action: dict) -> str:
    kind = action['type']
    clicks = {'click': 'Click', 'doubleClick': 'Double-click', 'rightClick': 'Right-click'}
    if kind in clicks:
        return f"{clicks[kind]} at {action['x']}, {action['y']}"
    if kind == 'press':
        return f"Press {action['key']}"
    if kind == 'scroll':
        return f"Scroll {action['clicks']} clicks"
    if kind == 'wait':
        return f"Wait {action['ms']} ms"
    return 'Type text'


def _image(filename, recipe_id):
    if not filename:
        raise ValueError('This step has no screenshot.')
    if recipe_id is None:
        path = Path(filename)
    else:
        from store import shot_path
        path = shot_path(recipe_id, filename)
    encoded = base64.b64encode(path.read_bytes()).decode('ascii')
    return {'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + encoded}}


def _suggestion(result, original, used):
    variable, text = result['variable'], result.get('text')
    if not isinstance(variable, dict) or not isinstance(text, str):
        raise ValueError('The model returned an invalid variable.')
    name = variable.get('name')
    if not isinstance(name, str) or not re.fullmatch('[a-z0-9_]+', name):
        raise ValueError('The variable name is invalid.')
    token = '{{' + name + '}}'
    if token not in text or '{{' in text.replace(token, ''):
        raise ValueError('The suggested text does not match its variable.')
    unique = name
    suffix = 2
    while unique in used:
        unique = f'{name}_{suffix}'
        suffix += 1
    secret = bool(variable.get('secret')) or (
        not any(c.isspace() for c in original) and any(c.isalpha() for c in original)
        and any(c.isdigit() for c in original))
    suggestion = Variable(name=unique, label=variable.get('label') or unique,
                          example='' if secret else variable.get('example') or '', secret=secret)
    return suggestion, text.replace(token, '{{' + unique + '}}')


def annotate_steps(recipe_name, app_hint, steps, settings, *, recipe_id=None, cancel=None, deadline=None):
    # Keep the task name and app hint local. Send only the two images and action.
    comments = Comments()
    variables, replacements, used = [], {}, set()
    for step in steps:
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        action = step.action
        timeout = 90
        if deadline is not None:
            remaining = deadline - monotonic()
            if remaining <= 0.05:
                comments[step.id] = fallback(action)
                comments.failed += 1
                continue
            timeout = max(1.0, min(90.0, remaining))
        try:
            content = [_image(step.before, recipe_id), _image(step.after, recipe_id),
                       {'type': 'text', 'text': json.dumps(action, ensure_ascii=False)}]
            reply = chat(settings, [{'role': 'system', 'content': SYSTEM_PROMPT},
                                    {'role': 'user', 'content': content}],
                         timeout=timeout, deadline=deadline)
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            result = json.loads(reply.removeprefix('```json').strip().removesuffix('```'))
            description = result.get('description') if isinstance(result, dict) else None
            if not isinstance(description, str) or not description.strip():
                raise ValueError('The model did not describe the action.')
            if action['type'] == 'type' and result.get('variable') is not None:
                variable, text = _suggestion(result, action['text'], used)
                if variable.secret and action['text'] in description:
                    description = 'Type the secret value.'
                used.add(variable.name)
                variables.append(variable)
                replacements[step.id] = text
            comments[step.id] = description.strip()
        except Cancelled:
            raise
        except (AIError, OSError, ValueError, TypeError, KeyError, RecursionError):
            comments[step.id] = fallback(action)
            comments.failed += 1
    return comments, variables, replacements
