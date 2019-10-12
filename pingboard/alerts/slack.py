import requests

from pingboard.alerts.error import AlertError


def send(conf, subject, body):
    text = f'*{escape(subject)}*\n{escape(body)}'
    try:
        r = requests.post(conf['webhook'], json={'text': text}, timeout=10)
    except requests.RequestException as e:
        # the message of e has the secret webhook url
        raise AlertError(e.__class__.__name__)
    if r.status_code != 200:
        raise AlertError(f'slack answered with status {r.status_code}')


def escape(text):
    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
