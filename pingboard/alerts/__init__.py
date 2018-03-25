from flask import current_app

from pingboard import store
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
        for outage, kind in store.alerts_to_send(site.id, channel):
            try:
                module.send(conf[channel], subject(site, kind),
                            body(site, outage))
            except AlertError as e:
                current_app.logger.error('%s not sent: %s', channel,
                                         e.args[0])
                # skip it for the rest, next run will try again
                broken.add(channel)
                break
            store.save_sent(outage, channel, kind)


def subject(site, kind):
    return '%s is %s' % (site.name, 'down' if kind == 'down' else 'back')


def body(site, outage):
    lines = [site.url, 'reason: %s' % outage.reason,
             'down from %s UTC' % outage.started_at]
    if outage.ended_at:
        lines.append('ok again at %s UTC, after %s' % (outage.ended_at,
                                                       outage.length()))
    return '\n'.join(lines)
