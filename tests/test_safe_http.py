import socket
import socketserver
import threading
import time
from http.server import BaseHTTPRequestHandler
from unittest import mock

import pytest

from pingboard import checks
from pingboard.models import Site
from pingboard.safe_http import connect, is_public


class Handler(BaseHTTPRequestHandler):

    def do_GET(self):
        if self.path == '/slow':
            return self.slow()
        self.send_response(302 if self.path.startswith('/go') else 200)
        if self.path.startswith('/go'):
            self.send_header('Location', self.path[4:])
        self.end_headers()
        self.wfile.write(self.headers['User-Agent'].encode('ascii'))

    def slow(self):
        self.send_response(200)
        self.end_headers()
        try:
            while True:
                self.wfile.write(b'x')
                time.sleep(0.05)
        except OSError:
            pass

    def log_message(self, *args):
        pass


@pytest.fixture(scope='module')
def url():
    server = socketserver.ThreadingTCPServer(('127.0.0.1', 0), Handler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever)
    thread.daemon = True
    thread.start()
    yield 'http://127.0.0.1:%d/' % server.server_address[1]
    server.shutdown()
    server.server_close()


@pytest.mark.parametrize('address, public', [
    ('93.184.216.34', True),
    ('127.0.0.1', False),
    ('10.1.2.3', False),
    ('172.16.0.1', False),
    ('192.168.1.1', False),
    ('169.254.169.254', False),
    ('100.64.0.1', False),
    ('0.0.0.0', False),
    ('224.0.0.1', False),
    ('255.255.255.255', False),
    ('2606:2800:220:1::1', True),
    ('::1', False),
    ('::', False),
    ('fe80::1%eth0', False),
    ('fd00::1', False),
    ('ff02::1', False),
    ('::ffff:127.0.0.1', False),
    ('2002:7f00:1::', False),
    ('64:ff9b::7f00:1', False),
])
def test_is_public(address, public):
    assert is_public(address) is public


def test_private_address_is_blocked(url):
    port = url.split(':')[-1]
    for host in ('127.0.0.1', 'localhost', '2130706433', '127.1', '0'):
        result = checks.check('http://%s:%s' % (host, port))
        assert result['error'] == 'private address', host


def test_closed_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    pytest.raises(OSError, connect, '127.0.0.1', port, 5, True)


def test_port(url):
    address = url[7:].strip('/')
    site = Site(kind='tcp', url=address, expect_status='200')
    assert checks.check_site(site.target())['error'] == 'private address'
    result = checks.check_site(site.target(), allow_private=True)
    assert result['ok'] is True and result['ms'] >= 0


def test_port_timeout():
    with mock.patch('pingboard.checks.connect', side_effect=socket.timeout):
        assert checks.check_port('a:1') == {'ok': False, 'ms': None,
                                            'error': 'timeout'}


def test_private_address_is_allowed(url):
    result = checks.check(url, checks.USER_AGENT, allow_private=True)
    assert result['ok'] is True


def test_redirect_to_private_address(url):
    def only_first(address, seen=[]):
        seen.append(address)
        return len(seen) == 1

    with mock.patch('pingboard.safe_http.is_public', only_first):
        result = checks.check(url + 'go/' + url.replace('127.0.0.1',
                                                        'localhost'))
    assert result['error'] == 'private address'


def test_proxy_from_environment_is_not_used(url, monkeypatch):
    monkeypatch.setenv('http_proxy', url)
    result = checks.check('http://10.0.0.1/')
    assert result['error'] == 'private address'


def test_slow_body_is_cut(url, monkeypatch):
    monkeypatch.setattr(checks, 'TOTAL_TIMEOUT', 0.3)
    start = time.time()
    result = checks.check(url + 'slow', 'y', allow_private=True)
    assert result['error'] == 'timeout'
    assert time.time() - start < 3
