import json
import os
import re
import shutil
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from models import Recipe, Settings

DEFAULT = 'Library/Application Support/Scribe' if sys.platform == 'darwin' else '.local/share/scribe'
ROOT = Path(os.environ.get('SCRIBE_HOME') or Path.home() / DEFAULT).expanduser().resolve()


def _id(value):
    if not re.fullmatch('[a-zA-Z0-9_-]+', value):
        raise ValueError('Use a valid ID.')
    return value


def shot_path(recipe_id, filename):
    if not re.fullmatch(r'[a-zA-Z0-9_-]+\.jpg', filename):
        raise ValueError('Use a valid screenshot name.')
    return ROOT / 'shots' / _id(recipe_id) / filename


def _save(path, data):
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.parent.mkdir(mode=0o700, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False, mode='w', encoding='utf8') as tmp:
        try:
            os.fchmod(tmp.fileno(), 0o600)
            json.dump(data, tmp, ensure_ascii=False, indent=2)
            tmp.flush()
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def _recent(folder):
    return sorted((ROOT / folder).glob('*.json'), key=lambda p: p.stat().st_mtime_ns, reverse=True)


def save_recipe(recipe):
    _save(ROOT / 'recipes' / f'{_id(recipe.id)}.json', recipe.model_dump())


def load_recipe(rid):
    return Recipe.model_validate_json((ROOT / 'recipes' / f'{_id(rid)}.json').read_bytes())


def list_recipes():
    return [load_recipe(p.stem) for p in _recent('recipes')]


def delete_recipe(rid):
    (ROOT / 'recipes' / f'{_id(rid)}.json').unlink()
    folder = ROOT / 'shots' / rid
    if folder.is_dir():
        shutil.rmtree(folder)


def save_run(run):
    _save(ROOT / 'runs' / f'{_id(run["id"])}.json', run)


def list_runs(limit=50):
    return [json.loads(p.read_bytes()) for p in _recent('runs')[:limit]]


def settings():
    path = ROOT / 'settings.json'
    return Settings.model_validate_json(path.read_bytes()) if path.exists() else Settings()


def save_settings(settings):
    _save(ROOT / 'settings.json', settings.model_dump())
