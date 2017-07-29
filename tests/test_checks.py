# coding: utf-8
import socket

import mock
import requests

from pingboard import checks


def get_returns(status, body=b'', encoding='utf-8'):
    response = mock.Mock(status_code=status, encoding=encoding)
    response.iter_content.return_value = iter([body])
    return mock.patch('pingboard.checks.requests.get', return_value=response)


def get_raises(error):
    return mock.patch('pingboard.checks.requests.get', side_effect=error)


def test_200_is_ok():
    with get_returns(200):
        result = checks.check('http://a/')
    assert result['ok'] is True
    assert result['status_code'] == 200
    assert result['error'] is None
    assert result['ms'] >= 0


def test_expected_text():
    for body, encoding, ok in ((u'<p>café</p>'.encode('utf-8'), 'utf-8', True),
                               (u'café'.encode('latin-1'), 'latin-1', True),
                               (u'café'.encode('utf-8'), None, True),
                               (b'other', 'utf-8', False)):
        with get_returns(200, body, encoding):
            result = checks.check('http://a/', u'café')
        assert result['ok'] == ok
        assert result['error'] == (None if ok else 'text not found')


def test_body_is_cut():
    with get_returns(200) as get:
        chunks = iter([b'x' * 8192] * 1000)
        get.return_value.iter_content.return_value = chunks
        assert checks.check('http://a/', 'y')['ok'] is False
    assert len(list(chunks)) == 1000 - checks.MAX_BODY // 8192


def test_slow_body_is_timeout():
    with get_returns(200, b'x'):
        with mock.patch('pingboard.checks.READ_TIMEOUT', 0):
            assert checks.check('http://a/', 'x')['error'] == 'timeout'


def test_other_status_codes():
    for status, codes, ok in ((401, [200, 401], True), (200, [401], False),
                              (500, [200, 401], False)):
        with get_returns(status) as get:
            assert checks.check('http://a/', ok_codes=codes)['ok'] == ok
        assert get.call_args[1]['allow_redirects'] is True
    with get_returns(301) as get:
        assert checks.check('http://a/', ok_codes=[301])['ok'] is True
    assert get.call_args[1]['allow_redirects'] is False


def test_500_is_down():
    with get_returns(500):
        result = checks.check('http://a/')
    assert result['ok'] is False
    assert result['status_code'] == 500
    assert result['error'] == 'status 500'


def test_timeout():
    for error in (requests.Timeout(), socket.timeout()):
        with get_raises(error):
            result = checks.check('http://a/')
        assert result['ok'] is False
        assert result['error'] == 'timeout'
        assert result['ms'] is None


def test_dead_host():
    with get_raises(requests.ConnectionError('http://a/?key=secret')):
        result = checks.check('http://a/')
    assert result['ok'] is False
    assert result['error'] == 'ConnectionError'


def test_sends_timeout_and_user_agent():
    with get_returns(200) as get:
        checks.check('http://a/')
    kwargs = get.call_args[1]
    assert kwargs['timeout'] == checks.TIMEOUT
    assert kwargs['headers']['User-Agent'] == checks.USER_AGENT
    assert kwargs['stream'] is True
