import re
import socket
import time
from contextlib import closing
from threading import Timer

import requests

from pingboard.certs import end_date
from pingboard.dns_check import check_dns
from pingboard.safe_http import PrivateAddress, SafeSession, connect

TIMEOUT = 10
# for everything, a slow server can send one byte at a time
TOTAL_TIMEOUT = 30
RETRY_WAIT = 3
MAX_BODY = 512 * 1024
USER_AGENT = 'pingboard/0.1'


def check_twice(target, allow_private=False):
    result = check_site(target, allow_private)
    if result['ok'] or result['error'] == 'private address':
        return result
    # one lost packet is not a failure
    time.sleep(RETRY_WAIT)
    return check_site(target, allow_private)


def check_site(target, allow_private=False):
    if target.kind == 'tcp':
        return check_port(target.url, allow_private)
    if target.kind == 'dns':
        return check_dns(target.url, target.record, target.expect_text)
    return check(target.url, target.expect_text, target.ok_codes,
                 allow_private)


def split_port(address):
    host, _, port = address.rpartition(':')
    if not re.match(r'[\w.-]+$|\[[0-9a-fA-F:.]+\]$', host):
        raise ValueError('address must be like mail.example.com:25')
    if not re.match('[0-9]{1,5}$', port) or not 0 < int(port) < 65536:
        raise ValueError('port must be from 1 to 65535')
    return host.strip('[]'), int(port)


def check_port(address, allow_private=False):
    result = {'ok': False, 'ms': None, 'error': None}
    start = time.time()
    try:
        host, port = split_port(address)
        connect(host, port, TIMEOUT, allow_private).close()
        result['ms'] = int((time.time() - start) * 1000)
        result['ok'] = True
    except socket.timeout:
        result['error'] = 'timeout'
    except PrivateAddress:
        result['error'] = 'private address'
    except Exception as e:
        result['error'] = e.__class__.__name__
    return result


def check(url, expect_text=None, ok_codes=(200,), allow_private=False):
    result = {'ok': False, 'status_code': None, 'ms': None, 'error': None,
              'cert_end': None}
    # a redirect is followed, but not when it is the expected answer
    follow = not any(300 <= code < 400 for code in ok_codes)
    session = SafeSession(allow_private)
    session.headers['User-Agent'] = USER_AGENT
    start = time.time()
    timer = Timer(TOTAL_TIMEOUT, session.cut)
    timer.start()
    try:
        # stream=True so a big page is not downloaded
        with closing(session.get(url, timeout=TIMEOUT, stream=True,
                                 allow_redirects=follow)) as r:
            result['ms'] = int((time.time() - start) * 1000)
            result['status_code'] = r.status_code
            result['error'] = find_error(r, expect_text, ok_codes)
            result['ok'] = result['error'] is None
    except (requests.Timeout, socket.timeout):
        result['error'] = 'timeout'
    except PrivateAddress:
        result['error'] = 'private address'
    except Exception as e:
        # one broken site must not stop the other checks
        result['error'] = e.__class__.__name__
    finally:
        timer.cancel()
        if session.certs:
            result['cert_end'] = end_date(session.certs[0])
        session.close()
    if not result['ok'] and time.time() - start >= TOTAL_TIMEOUT:
        result['error'] = 'timeout'
    return result


def find_error(response, expect_text, ok_codes):
    if response.status_code not in ok_codes:
        return f'status {response.status_code}'
    if expect_text and expect_text not in read_text(response):
        return 'text not found'


def read_text(response):
    body = b''
    for chunk in response.iter_content(8192):
        body += chunk
        if len(body) >= MAX_BODY:
            break
    try:
        return body.decode(response.encoding or 'utf-8', 'replace')
    except LookupError:
        # the server sent a charset that does not exist
        return body.decode('utf-8', 'replace')
