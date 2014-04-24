import socket
import time
from contextlib import closing

import requests

TIMEOUT = 10
USER_AGENT = 'pingboard/0.1'

# requests has no read timeout when stream=True, so set it here
socket.setdefaulttimeout(TIMEOUT)


def check(url):
    result = {'ok': False, 'status_code': None, 'ms': None, 'error': None}
    headers = {'User-Agent': USER_AGENT}
    start = time.time()
    try:
        # stream=True so a big page is not downloaded
        with closing(requests.get(url, headers=headers, timeout=TIMEOUT,
                                  stream=True)) as r:
            result['ms'] = int((time.time() - start) * 1000)
            result['status_code'] = r.status_code
            result['ok'] = r.status_code == 200
            if not result['ok']:
                result['error'] = 'status %d' % r.status_code
    except (requests.Timeout, socket.timeout):
        result['error'] = 'timeout'
    except Exception as e:
        # one broken site must not stop the other checks
        result['error'] = e.__class__.__name__
    return result
