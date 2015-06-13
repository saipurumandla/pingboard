#!/usr/bin/env python
import argparse
import fcntl
import logging
import logging.handlers
import os
import smtplib
import socket
import sqlite3
import sys
import time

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


def read_yaml(path):
    try:
        with open(path) as f:
            data = yaml.safe_load(f)
    except IOError as e:
        raise ConfigError('cannot read %s: %s' % (path, e.strerror))
    except yaml.YAMLError as e:
        raise ConfigError('%s is not valid yaml: %s' % (path, e))
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ConfigError('%s needs names and values' % path)
    return data


def load_config(path):
    data = read_yaml(path)
    if data.get('mail') is not None:
        check_mail(data['mail'])
    return data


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


def send_alert(db, mail, site, result, at):
    alerted = store.is_alerted(db, site['id'])
    if result['ok'] and alerted:
        alerts.site_up(mail, site, at)
        store.set_alerted(db, site['id'], False)
    elif store.fails_in_row(db, site['id']) >= FAILS_FOR_ALERT and not alerted:
        alerts.site_down(mail, site, result, at)
        store.set_alerted(db, site['id'], True)


def run(db, conf, quiet=False):
    mail = conf.get('mail')
    failed = 0
    for site in store.active_sites(db):
        result = check(site['url'])
        at = store.save_check(db, site['id'], result)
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
                send_alert(db, mail, site, result, at)
            except (smtplib.SMTPException, socket.error) as e:
                error('mail not sent: %s' % e)
                # skip mail for the rest, next run will try again
                mail = None
    return 1 if failed else 0


def report(db, count):
    for site, checks in store.last_checks(db, count):
        print site['name'].encode('utf-8')
        if not checks:
            print '  no checks yet'
        for c in checks:
            state = '%d ms' % c['ms'] if c['ok'] else 'DOWN  %s' % c['error']
            print '  %s  %s' % (store.to_local(c['at']), state)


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
    if args.command == 'report':
        return show_report(args.db, args.count)
    if args.command == 'import':
        return import_sites(args.db, args.file)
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


def import_sites(path, filename):
    try:
        sites = load_sites(filename)
        db = store.connect(path)
        paused = store.import_sites(db, sites)
    except ConfigError as e:
        error(str(e))
        return 2
    except sqlite3.Error as e:
        error('cannot write %s: %s' % (path, e))
        return 2
    print '%d sites imported' % len(sites)
    for name in paused:
        print ('not in file, paused: %s' % name).encode('utf-8')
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
