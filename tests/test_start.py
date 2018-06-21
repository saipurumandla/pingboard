from unittest import mock

import pytest

import pingboard
from pingboard import app, auth


@pytest.fixture
def config(tmpdir, monkeypatch):
    path = tmpdir.join('config.yaml')
    monkeypatch.setitem(app.config, 'CONFIG', str(path))
    monkeypatch.setattr(app.logger, 'handlers', [])
    return path


def test_start(config):
    config.write('secret_key: "%s"\nadmin_password_hash: "%s"\n' % (
        'x' * 32, auth.make_hash('long enough')))
    with mock.patch('pingboard.scheduler.start') as start:
        assert pingboard.start() is app
    assert start.call_count == 1


def test_start_without_password(config):
    config.write('secret_key: "%s"\n' % ('x' * 32))
    with pytest.raises(SystemExit) as e:
        pingboard.start()
    assert 'admin_password_hash is missing' in str(e.value)
