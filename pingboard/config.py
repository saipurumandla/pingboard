import yaml

from pingboard import store


class ConfigError(Exception):
    pass


def read_yaml(path):
    try:
        # bytes, yaml knows it is utf-8 and python 3 can guess wrong
        with open(path, 'rb') as f:
            data = yaml.safe_load(f)
    except OSError as e:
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
    if data.get('slack') is not None:
        check_slack(data['slack'])
    keep = data.get('keep_days', 90)
    # the month chart needs all checks
    if not isinstance(keep, int) or keep < 31:
        raise ConfigError('keep_days must be 31 or more')
    return data


def check_mail(mail):
    if not isinstance(mail, dict):
        raise ConfigError('mail: needs from and to')
    if isinstance(mail.get('to'), str):
        mail['to'] = [mail['to']]
    if not mail.get('from') or not mail.get('to'):
        raise ConfigError('mail: needs from and to')
    if mail.get('user') and not mail.get('password'):
        raise ConfigError('mail: user is set but password is missing')


def check_slack(slack):
    webhook = slack.get('webhook') if isinstance(slack, dict) else None
    if not isinstance(webhook, str) or not webhook.startswith('http'):
        raise ConfigError('slack: webhook must be an url')


def load_sites(path):
    sites = read_yaml(path).get('sites')
    if not isinstance(sites, list) or not sites:
        raise ConfigError('%s needs a "sites" list' % path)
    names = set()
    for n, site in enumerate(sites, 1):
        if not isinstance(site, dict):
            raise ConfigError('site %d: needs name and url' % n)
        try:
            site.setdefault('kind', 'http')
            site['name'], site['url'] = store.clean_site(
                site.get('name'), site.get('url'), site['kind'])
        except ValueError as e:
            raise ConfigError('site %d: %s' % (n, e))
        if site['name'] in names:
            raise ConfigError('site %d: name is used twice' % n)
        names.add(site['name'])
    return sites
