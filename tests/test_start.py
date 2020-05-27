import logging
from unittest import mock

import pytest

import pingboard
from pingboard import auth


@pytest.fixture
def config(tmpdir, monkeypatch):
    path = tmpdir.join('config.yaml')
    monkeypatch.setenv('PINGBOARD_CONFIG', str(path))
    monkeypatch.setenv('PINGBOARD_DB', str(tmpdir.join('test.db')))
    yield path
    logging.getLogger('pingboard').handlers = []


def test_start(config):
    config.write('secret_key: "%s"\nadmin_password_hash: "%s"\n' % (
        'x' * 32, auth.make_hash('long enough')))
    with mock.patch('pingboard.scheduler.start') as start:
        app = pingboard.start()
    assert start.call_args[0][0] is app
    assert app.test_client().get('/login').status_code == 200


def test_start_without_password(config, capsys):
    config.write('secret_key: "%s"\n' % ('x' * 32))
    with pytest.raises(SystemExit) as e:
        pingboard.start()
    assert e.value.code == 4
    assert 'admin_password_hash is missing' in capsys.readouterr().err
