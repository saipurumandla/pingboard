#!/usr/bin/env python
import argparse
import sqlite3
import sys

import yaml

import store
from checks import check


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
    return data


def check_site(n, site):
    if not isinstance(site, dict):
        raise ConfigError('site %d: needs name and url' % n)
    for key in ('name', 'url'):
        if not isinstance(site.get(key), basestring) or not site[key].strip():
            raise ConfigError('site %d: %s is missing' % (n, key))
    if not site['url'].lower().startswith(('http://', 'https://')):
        raise ConfigError('site %d: url must start with http or https' % n)


def run(db, sites):
    failed = 0
    for site in sites:
        result = check(site['url'])
        store.save_check(db, store.site_id(db, site['name'], site['url']),
                         result)
        if result['ok']:
            line = '%-20s ok    %d ms' % (site['name'], result['ms'])
        else:
            line = '%-20s DOWN  %s' % (site['name'], result['error'])
            failed += 1
        print line.encode('utf-8')
    return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser(description='check if sites are up')
    parser.add_argument('-c', '--config', default='sites.yaml')
    parser.add_argument('-d', '--db', default='pingboard.db')
    args = parser.parse_args()
    try:
        conf = load_config(args.config)
        db = store.connect(args.db)
    except ConfigError as e:
        print >>sys.stderr, 'pingboard: %s' % e
        return 2
    except sqlite3.Error as e:
        print >>sys.stderr, 'pingboard: cannot open %s: %s' % (args.db, e)
        return 2
    return run(db, conf['sites'])


if __name__ == '__main__':
    sys.exit(main())
