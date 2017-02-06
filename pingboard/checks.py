import socket
import time
from contextlib import closing
from threading import Timer

import requests

TIMEOUT = 10
# for the whole page, a slow server can send one byte at a time
READ_TIMEOUT = 30
MAX_BODY = 512 * 1024
USER_AGENT = 'pingboard/0.1'


def check(url, expect_text=None, ok_codes=(200,)):
    result = {'ok': False, 'status_code': None, 'ms': None, 'error': None}
    headers = {'User-Agent': USER_AGENT}
    # a redirect is followed, but not when it is the expected answer
    follow = not any(300 <= code < 400 for code in ok_codes)
    start = time.time()
    try:
        # stream=True so a big page is not downloaded
        with closing(requests.get(url, headers=headers, timeout=TIMEOUT,
                                  allow_redirects=follow, stream=True)) as r:
            result['ms'] = int((time.time() - start) * 1000)
            result['status_code'] = r.status_code
            if r.status_code not in ok_codes:
                result['error'] = 'status %d' % r.status_code
            elif expect_text and expect_text not in read_text(r):
                result['error'] = 'text not found'
            else:
                result['ok'] = True
    except (requests.Timeout, socket.timeout):
        result['error'] = 'timeout'
    except Exception as e:
        # one broken site must not stop the other checks
        result['error'] = e.__class__.__name__
    return result


def read_text(response):
    # iter_content waits for a full chunk, so a slow server needs a timer
    sock = response.raw._fp.fp._sock
    timer = Timer(READ_TIMEOUT, sock.shutdown, [socket.SHUT_RDWR])
    start = time.time()
    timer.start()
    body = b''
    try:
        for chunk in response.iter_content(8192):
            body += chunk
            if len(body) >= MAX_BODY:
                break
        if time.time() - start >= READ_TIMEOUT:
            raise requests.Timeout()
    finally:
        timer.cancel()
    return body.decode(response.encoding or 'utf-8', 'replace')
