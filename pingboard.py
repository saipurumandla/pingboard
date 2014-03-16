#!/usr/bin/env python
import argparse
import sys

import yaml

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


def run(sites):
    failed = 0
    for site in sites:
        ok, info = check(site['url'])
        line = '%-20s %-5s %s' % (site['name'], 'ok' if ok else 'DOWN', info)
        print line.encode('utf-8')
        if not ok:
            failed += 1
    return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser(description='check if sites are up')
    parser.add_argument('-c', '--config', default='sites.yaml')
    args = parser.parse_args()
    try:
        conf = load_config(args.config)
    except ConfigError as e:
        print >>sys.stderr, 'pingboard: %s' % e
        return 2
    return run(conf['sites'])


if __name__ == '__main__':
    sys.exit(main())
