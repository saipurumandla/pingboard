import pytest

from pingboard import store, tokens
from pingboard.models import ApiToken, Site

OK = {'ok': True, 'status_code': 200, 'ms': 12, 'error': None}
DOWN = {'ok': False, 'status_code': None, 'ms': None, 'error': 'timeout'}


def add(name, result=None, **values):
    site = Site(name=name, url='http://secret/', **values)
    store.save_site(site)
    if result:
        store.save_check(site, result)
    return site


@pytest.fixture
def get(app):
    def get(path, **headers):
        r = app.test_client().get(path, headers=headers)
        return r.status_code, r.get_json()
    return get


def test_status(database, get):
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


def test_token(database, get):
    site = add('hidden', OK)
    store.save_check(site, DOWN)
    token = tokens.create('script')
    assert ApiToken.query.one().token_hash != token
    for header in ('', token, 'Bearer', 'Bearer x', 'Basic ' + token):
        for path in ('/api/sites', '/api/sites/1/checks',
                     '/api/sites/9/checks'):
            code, data = get(path, Authorization=header)
            assert code == 401 and list(data) == ['error'], header

    good = {'Authorization': 'Bearer ' + token}
    code, data = get('/api/sites', **good)
    assert code == 200
    assert data['sites'][0]['url'] == 'http://secret/'
    assert data['sites'][0]['last_check']['error'] == 'timeout'
    checks = get('/api/sites/1/checks', **good)[1]['checks']
    assert [c['ok'] for c in checks] == [False, True]
    checks = get('/api/sites/1/checks?before=2', **good)[1]['checks']
    assert [c['id'] for c in checks] == [1]
    assert get('/api/sites/9/checks', **good)[0] == 404
    assert ApiToken.query.one().used_at is not None

    database.session.delete(ApiToken.query.one())
    assert get('/api/sites', **good)[0] == 401
