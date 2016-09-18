import socket

import mock
import requests
from nose.tools import eq_

from pingboard import checks


def get_returns(status):
    response = mock.Mock(status_code=status)
    return mock.patch('pingboard.checks.requests.get', return_value=response)


def get_raises(error):
    return mock.patch('pingboard.checks.requests.get', side_effect=error)


def test_200_is_ok():
    with get_returns(200):
        result = checks.check('http://a/')
    eq_(result['ok'], True)
    eq_(result['status_code'], 200)
    eq_(result['error'], None)
    assert result['ms'] >= 0


def test_500_is_down():
    with get_returns(500):
        result = checks.check('http://a/')
    eq_(result['ok'], False)
    eq_(result['status_code'], 500)
    eq_(result['error'], 'status 500')


def test_timeout():
    for error in (requests.Timeout(), socket.timeout()):
        with get_raises(error):
            result = checks.check('http://a/')
        eq_(result['ok'], False)
        eq_(result['error'], 'timeout')
        eq_(result['ms'], None)


def test_dead_host():
    with get_raises(requests.ConnectionError('http://a/?key=secret')):
        result = checks.check('http://a/')
    eq_(result['ok'], False)
    eq_(result['error'], 'ConnectionError')


def test_sends_timeout_and_user_agent():
    with get_returns(200) as get:
        checks.check('http://a/')
    kwargs = get.call_args[1]
    eq_(kwargs['timeout'], checks.TIMEOUT)
    eq_(kwargs['headers']['User-Agent'], checks.USER_AGENT)
    eq_(kwargs['stream'], True)
