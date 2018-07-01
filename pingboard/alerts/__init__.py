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
        if not conf.get(channel) or channel in broken:
            continue
        if not getattr(site, 'alert_' + channel):
            continue
        for title, text, done in messages(site, channel):
            try:
                module.send(conf[channel], title, text)
            except AlertError as e:
                current_app.logger.error('%s not sent: %s', channel,
                                         e.args[0])
                # skip it for the rest, next run will try again
                broken.add(channel)
                break
            done()


def messages(site, channel):
    for outage, kind in store.alerts_to_send(site.id, channel):
        yield (subject(site, kind), body(site, outage),
               partial(store.save_sent, outage, channel, kind))
    if certs.need_warning(site, channel):
        yield (f'{site.name}: certificate ends soon', cert_body(site),
               partial(certs.save_warning, site, channel))


def subject(site, kind):
    return '%s is %s' % (site.name, 'down' if kind == 'down' else 'back')


def body(site, outage):
    lines = [site.url, 'reason: %s' % outage.reason,
             'down from %s UTC' % outage.started_at]
    if outage.ended_at:
        lines.append('ok again at %s UTC, after %s' % (outage.ended_at,
                                                       outage.length()))
    return '\n'.join(lines)


def cert_body(site):
    days = max(certs.days_left(site.cert_end), 0)
    return (f'{site.url}\ncertificate ends at {site.cert_end} UTC, '
            f'{days} days left')
