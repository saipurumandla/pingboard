import fcntl
import logging
import smtplib
import socket
import time
from datetime import timedelta

from flask import current_app

from pingboard import alerts, store
from pingboard.checks import check
from pingboard.models import utc_now

# seconds between two looks for sites to check
TICK = 30


def setup_log():
    handler = logging.StreamHandler()
    formatter = logging.Formatter('%(asctime)s UTC %(levelname)s %(message)s',
                                  '%Y-%m-%d %H:%M:%S')
    formatter.converter = time.gmtime
    handler.setFormatter(formatter)
    current_app.logger.addHandler(handler)


def lock(path):
    f = open(path, 'a')
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except IOError:
        return None
    return f


def send_alert(mail, site, last):
    if last.ok and site.alerted:
        alerts.site_up(mail, site, last)
        store.set_alerted(site, False)
    elif not site.alerted and store.open_outage(site.id):
        alerts.site_down(mail, site, last)
        store.set_alerted(site, True)


def due_sites(now=None):
    now = now or utc_now()
    for site, last in store.current_status():
        if site.paused:
            continue
        # a check takes some time, so a bit earlier is also fine
        wait = timedelta(minutes=site.interval, seconds=-TICK // 2)
        if last is None or now - last.at >= wait:
            yield site


def run(conf, sites):
    log = current_app.logger
    mail = conf.get('mail')
    for site in sites:
        last = store.save_check(site, check(site.url, site.expect_text,
                                             site.ok_codes()))
        if not last.ok:
            log.warning('%s is down: %s', site.name, last.error)
        store.save_outage(site, last)
        yield site, last

        if mail:
            try:
                send_alert(mail, site, last)
            except (smtplib.SMTPException, socket.error) as e:
                log.error('mail not sent: %s', e)
                # skip mail for the rest, next run will try again
                mail = None
