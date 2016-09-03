#!/usr/bin/env python
import argparse
import fcntl
import logging
import logging.handlers
import os
import smtplib
import socket
import sys
import time

from sqlalchemy.exc import SQLAlchemyError

import alerts
import store
from checks import check
from config import ConfigError, load_config, read_yaml
from models import db
from web import app

HERE = os.path.dirname(os.path.abspath(__file__))
FAILS_FOR_ALERT = 2

log = logging.getLogger('pingboard')
log.addHandler(logging.NullHandler())


def load_sites(path):
    sites = read_yaml(path).get('sites')
    if not isinstance(sites, list) or not sites:
        raise ConfigError('%s needs a "sites" list' % path)
    names = set()
    for n, site in enumerate(sites, 1):
        if not isinstance(site, dict):
            raise ConfigError('site %d: needs name and url' % n)
        try:
            site['name'], site['url'] = store.clean_site(site.get('name'),
                                                         site.get('url'))
        except ValueError as e:
            raise ConfigError('site %d: %s' % (n, e))
        if site['name'] in names:
            raise ConfigError('site %d: name is used twice' % n)
        names.add(site['name'])
    return sites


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


def send_alert(mail, site, last):
    if last.ok and site.alerted:
        alerts.site_up(mail, site, last)
        store.set_alerted(site, False)
    elif (not site.alerted and
          store.fails_in_row(site.id) >= FAILS_FOR_ALERT):
        alerts.site_down(mail, site, last)
        store.set_alerted(site, True)


def run(conf, quiet=False):
    mail = conf.get('mail')
    failed = 0
    for site in store.active_sites():
        last = store.save_check(site, check(site.url))
        if last.ok:
            line = '%-20s ok    %d ms' % (site.name, last.ms)
        else:
            line = '%-20s DOWN  %s' % (site.name, last.error)
            failed += 1
            log.warning('%s is down: %s', site.name, last.error)
        if not (quiet and last.ok):
            print line.encode('utf-8')

        if mail:
            try:
                send_alert(mail, site, last)
            except (smtplib.SMTPException, socket.error) as e:
                error('mail not sent: %s' % e)
                # skip mail for the rest, next run will try again
                mail = None
    return 1 if failed else 0


def report(count):
    for site, checks in store.last_checks(count):
        print site.name.encode('utf-8')
        if not checks:
            print '  no checks yet'
        for c in checks:
            state = '%d ms' % c.ms if c.ok else 'DOWN  %s' % c.error
            print '  %s  %s' % (store.to_local(c.at), state)
    return 0


def import_sites(filename):
    sites = load_sites(filename)
    paused = store.import_sites(sites)
    print '%d sites imported' % len(sites)
    for name in paused:
        print ('not in file, paused: %s' % name).encode('utf-8')
    return 0


def main():
    parser = argparse.ArgumentParser(description='check if sites are up')
    parser.add_argument('command', nargs='?', default='check',
                        choices=['check', 'report', 'import'])
    parser.add_argument('file', nargs='?', help='yaml file to import')
    parser.add_argument('-c', '--config',
                        default=os.path.join(HERE, 'config.yaml'))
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
    if args.command == 'import' and not args.file:
        parser.error('import needs a yaml file')
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + args.db
    try:
        if args.command == 'check':
            setup_log(args.log)
        with app.app_context():
            db.create_all()
            return run_command(args)
    except (ConfigError, IOError) as e:
        error(str(e))
        return 2
    except SQLAlchemyError as e:
        error('problem with %s: %s' % (args.db, getattr(e, 'orig', e)))
        return 2


def run_command(args):
    if args.command == 'report':
        return report(args.count)
    if args.command == 'import':
        return import_sites(args.file)
    conf = load_config(args.config)
    # keep the file open, lock is gone when it closes
    lock_file = lock(args.db + '.lock')
    if lock_file is None:
        error('last run is not finished')
        return 3
    try:
        return run(conf, args.quiet)
    except Exception:
        log.exception('run stopped')
        raise


if __name__ == '__main__':
    sys.exit(main())
