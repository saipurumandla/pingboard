import fcntl
import logging
import logging.handlers
import smtplib
import socket
import time

from flask import current_app

from pingboard import alerts, store
from pingboard.checks import check

FAILS_FOR_ALERT = 2


def setup_log(path):
    handler = logging.handlers.RotatingFileHandler(
        path, maxBytes=1024 * 1024, backupCount=3, encoding='utf-8')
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
    elif (not site.alerted and
          store.fails_in_row(site.id) >= FAILS_FOR_ALERT):
        alerts.site_down(mail, site, last)
        store.set_alerted(site, True)


def run(conf):
    log = current_app.logger
    mail = conf.get('mail')
    for site in store.active_sites():
        last = store.save_check(site, check(site.url))
        if not last.ok:
            log.warning('%s is down: %s', site.name, last.error)
        yield site, last

        if mail:
            try:
                send_alert(mail, site, last)
            except (smtplib.SMTPException, socket.error) as e:
                log.error('mail not sent: %s', e)
                # skip mail for the rest, next run will try again
                mail = None
