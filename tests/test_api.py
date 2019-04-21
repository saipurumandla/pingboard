import json

import pytest

from pingboard import app, store
from pingboard.models import Site

OK = {'ok': True, 'status_code': 200, 'ms': 12, 'error': None}
DOWN = {'ok': False, 'status_code': None, 'ms': None, 'error': 'timeout'}


def add(name, result=None, **values):
    site = Site(name=name, url='http://secret/', **values)
    store.save_site(site)
    if result:
        store.save_check(site, result)
    return site


def get(path, **headers):
    r = app.test_client().get(path, headers=headers)
    return r.status_code, json.loads(r.get_data(as_text=True))


def test_status(database):
    add('shop', OK, public=True)
    add('blog', DOWN, public=True)
    add('hidden', DOWN)
    code, data = get('/api/status')
    assert code == 200
    assert data.pop('time').endswith('Z')
    assert data == {'state': 'down',
                    'sites': [{'name': 'blog', 'state': 'down'},
                              {'name': 'shop', 'state': 'up'}]}


@pytest.mark.parametrize('states, worst', [
    ([], 'paused'), (['paused'], 'paused'), (['up', 'paused'], 'up'),
    (['up', 'maintenance'], 'maintenance'),
    (['maintenance', 'unknown'], 'unknown'),
    (['unknown', 'down'], 'down'),
])
def test_worst_state(states, worst):
    assert store.worst_state(states) == worst
