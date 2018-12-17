import re
import time

import dns.exception
import dns.resolver

TIMEOUT = 10


def clean_name(name):
    if not re.match(r'[\w-]+(\.[\w-]+)+\.?$', name):
        raise ValueError('address must be a name like example.com')
    return name


def check_dns(name, record='A', expected=None):
    result = {'ok': False, 'ms': None, 'error': None}
    start = time.time()
    try:
        values = ask(name, record)
    except dns.resolver.NXDOMAIN:
        result['error'] = 'name does not exist'
    except dns.resolver.NoAnswer:
        result['error'] = f'no {record} record'
    except dns.exception.Timeout:
        result['error'] = 'timeout'
    except Exception as e:
        result['error'] = e.__class__.__name__
    else:
        result['ms'] = int((time.time() - start) * 1000)
        if expected and clean_value(expected) not in values:
            result['error'] = f'{record} record is different'
        else:
            result['ok'] = True
    return result


def ask(name, record):
    resolver = dns.resolver.Resolver()
    resolver.lifetime = TIMEOUT
    return [clean_value(row.to_text()) for row in resolver.query(name, record)]


def clean_value(text):
    return text.strip().strip('"').rstrip('.').lower()
