import socket
from contextlib import closing

import requests

TIMEOUT = 10
USER_AGENT = 'pingboard/0.1'

# requests has no read timeout when stream=True, so set it here
socket.setdefaulttimeout(TIMEOUT)


def check(url):
    headers = {'User-Agent': USER_AGENT}
    try:
        # stream=True so a big page is not downloaded
        with closing(requests.get(url, headers=headers, timeout=TIMEOUT,
                                  stream=True)) as r:
            return r.status_code == 200, str(r.status_code)
    except (requests.Timeout, socket.timeout):
        return False, 'timeout'
    except Exception as e:
        # one broken site must not stop the other checks
        return False, e.__class__.__name__
