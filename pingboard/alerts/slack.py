import requests

from pingboard.alerts.error import AlertError


def send(conf, subject, body):
    text = '*%s*\n%s' % (escape(subject), escape(body))
    try:
        r = requests.post(conf['webhook'], json={'text': text}, timeout=10)
    except requests.RequestException as e:
        # the message of e has the secret webhook url
        raise AlertError(e.__class__.__name__)
    if r.status_code != 200:
        raise AlertError('slack answered with status %d' % r.status_code)


def escape(text):
    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
