import yaml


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


def check_mail(mail):
    if not isinstance(mail, dict):
        raise ConfigError('mail: needs from and to')
    if isinstance(mail.get('to'), basestring):
        mail['to'] = [mail['to']]
    if not mail.get('from') or not mail.get('to'):
        raise ConfigError('mail: needs from and to')
    if mail.get('user') and not mail.get('password'):
        raise ConfigError('mail: user is set but password is missing')
