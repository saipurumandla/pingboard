#!/usr/bin/env python
import argparse
import calendar
import fcntl
import logging
import logging.handlers
import os
import smtplib
import socket
import sqlite3
import sys
import time
from datetime import datetime

import yaml

import alerts
import store
from checks import check


HERE = os.path.dirname(os.path.abspath(__file__))
FAILS_FOR_ALERT = 2

log = logging.getLogger('pingboard')
log.addHandler(logging.NullHandler())


class ConfigError(Exception):
    pass


def load_config(path):
    try:
        with open(path) as f:
            data = yaml.safe_load(f)
    except IOError as e:
        raise ConfigError('cannot read %s: %s' % (path, e.strerror))
    except yaml.YAMLError as e:
        raise ConfigError('%s is not valid yaml: %s' % (path, e))

    if not isinstance(data, dict) or not isinstance(data.get('sites'), list):
        raise ConfigError('%s needs a "sites" list' % path)
    if not data['sites']:
        raise ConfigError('%s has no sites' % path)

    names = set()
    for n, site in enumerate(data['sites'], 1):
        check_site(n, site)
        if site['name'] in names:
            raise ConfigError('site %d: name is used twice' % n)
        names.add(site['name'])
    if data.get('mail') is not None:
        check_mail(data['mail'])
    return data


def check_site(n, site):
    if not isinstance(site, dict):
        raise ConfigError('site %d: needs name and url' % n)
    for key in ('name', 'url'):
        if not isinstance(site.get(key), basestring) or not site[key].strip():
            raise ConfigError('site %d: %s is missing' % (n, key))
    if not site['url'].lower().startswith(('http://', 'https://')):
        raise ConfigError('site %d: url must start with http or https' % n)


def check_mail(mail):
    if not isinstance(mail, dict):
        raise ConfigError('mail: needs from and to')
    if isinstance(mail.get('to'), basestring):
        mail['to'] = [mail['to']]
    if not mail.get('from') or not mail.get('to'):
        raise ConfigError('mail: needs from and to')
    if mail.get('user') and not mail.get('password'):
        raise ConfigError('mail: user is set but password is missing')


def setup_log(path):
    handler = logging.handlers.RotatingFileHandler(
        path, maxBytes=1024 * 1024, backupCount=3, encoding='utf-8')
    formatter = logging.Formatter('%(asctime)s UTC %(levelname)s %(message)s',
                                  '%Y-%m-%d %H:%M:%S')
    formatter.converter = time.gmtime
    handler.setFormatter(formatter)
    log.addHandler(handler)


def error(message):
    log.error(message)
    print >>sys.stderr, 'pingboard: %s' % message


def lock(path):
    f = open(path, 'a')
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except IOError:
        return None
    return f


def send_alert(db, mail, site, site_id, result, at):
    alerted = store.is_alerted(db, site_id)
    if result['ok'] and alerted:
        alerts.site_up(mail, site, at)
        store.set_alerted(db, site_id, False)
    elif store.fails_in_row(db, site_id) >= FAILS_FOR_ALERT and not alerted:
        alerts.site_down(mail, site, result, at)
        store.set_alerted(db, site_id, True)


def run(db, conf, quiet=False):
    mail = conf.get('mail')
    failed = 0
    for site in conf['sites']:
        result = check(site['url'])
        site_id = store.site_id(db, site['name'], site['url'])
        at = store.save_check(db, site_id, result)
        if result['ok']:
            line = '%-20s ok    %d ms' % (site['name'], result['ms'])
        else:
            line = '%-20s DOWN  %s' % (site['name'], result['error'])
            failed += 1
            log.warning('%s is down: %s', site['name'], result['error'])
        if not (quiet and result['ok']):
            print line.encode('utf-8')

        if mail:
            try:
                send_alert(db, mail, site, site_id, result, at)
            except (smtplib.SMTPException, socket.error) as e:
                error('mail not sent: %s' % e)
                # skip mail for the rest, next run will try again
                mail = None
    return 1 if failed else 0


def to_local(at):
    utc = datetime.strptime(at, '%Y-%m-%d %H:%M:%S')
    return datetime.fromtimestamp(calendar.timegm(utc.timetuple()))


def report(db, count):
    for site, checks in store.last_checks(db, count):
        print site['name'].encode('utf-8')
        if not checks:
            print '  no checks yet'
        for c in checks:
            state = '%d ms' % c['ms'] if c['ok'] else 'DOWN  %s' % c['error']
            print '  %s  %s' % (to_local(c['at']), state)


def main():
    parser = argparse.ArgumentParser(description='check if sites are up')
    parser.add_argument('command', nargs='?', default='check',
                        choices=['check', 'report'])
    parser.add_argument('-c', '--config',
                        default=os.path.join(HERE, 'sites.yaml'))
    parser.add_argument('-d', '--db',
                        default=os.path.join(HERE, 'pingboard.db'))
    parser.add_argument('-l', '--log',
                        default=os.path.join(HERE, 'pingboard.log'))
    parser.add_argument('-q', '--quiet', action='store_true',
                        help='print only failed sites')
    parser.add_argument('-n', '--count', type=int, default=10,
                        help='checks for each site in report')
    args = parser.parse_args()
    if args.count < 1:
        parser.error('count must be 1 or more')
    if args.command == 'report':
        return show_report(args.db, args.count)
    try:
        setup_log(args.log)
    except IOError as e:
        print >>sys.stderr, 'pingboard: cannot write %s: %s' % (args.log, e)
        return 2
    try:
        return run_checks(args)
    except Exception:
        log.exception('run stopped')
        raise


def show_report(path, count):
    if not os.path.exists(path):
        error('no database %s yet' % path)
        return 2
    try:
        report(store.connect(path), count)
    except sqlite3.Error as e:
        error('cannot read %s: %s' % (path, e))
        return 2
    return 0


def run_checks(args):
    try:
        conf = load_config(args.config)
        # keep the file open, lock is gone when it closes
        lock_file = lock(args.db + '.lock')
        if lock_file is None:
            error('last run is not finished')
            return 3
        db = store.connect(args.db)
    except ConfigError as e:
        error(str(e))
        return 2
    except (sqlite3.Error, IOError) as e:
        error('cannot open %s: %s' % (args.db, e))
        return 2
    return run(db, conf, args.quiet)


if __name__ == '__main__':
    sys.exit(main())
