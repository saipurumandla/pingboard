from functools import partial

from flask import current_app

from pingboard import certs, store
from pingboard.alerts import mail, slack
from pingboard.alerts.error import AlertError

CHANNELS = (('mail', mail), ('slack', slack))


def notify(conf, site, broken):
    # still down after maintenance, then the alert goes out
    if site.in_maintenance():
        return
    for channel, module in CHANNELS:
        wanted = conf.get(channel) and getattr(site, 'alert_' + channel)
        if wanted and channel not in broken:
            try:
                send_all(conf[channel], site, channel, module)
            except AlertError as e:
                current_app.logger.error('%s not sent: %s', channel, e)
                # skip it for the rest, next run will try again
                broken.add(channel)


def send_all(conf, site, channel, module):
    for title, text, done in messages(site, channel):
        module.send(conf, title, text)
        done()


def messages(site, channel):
    for outage, kind in store.alerts_to_send(site.id, channel):
        yield (subject(site, kind), body(site, outage),
               partial(store.save_sent, outage, channel, kind))
    if certs.need_warning(site, channel):
        yield (f'{site.name}: certificate ends soon', cert_body(site),
               partial(certs.save_warning, site, channel))


def subject(site, kind):
    return f"{site.name} is {'down' if kind == 'down' else 'back'}"


def body(site, outage):
    lines = [site.url, f'reason: {outage.reason}',
             f'down from {outage.started_at} UTC']
    if outage.ended_at:
        lines.append(f'ok again at {outage.ended_at} UTC, '
                     f'after {outage.length()}')
    return '\n'.join(lines)


def cert_body(site):
    days = max(certs.days_left(site.cert_end), 0)
    return (f'{site.url}\ncertificate ends at {site.cert_end} UTC, '
            f'{days} days left')
