from unittest import mock

import dns.exception
import dns.resolver
import pytest

from pingboard import checks
from pingboard.dns_check import check_dns
from pingboard.models import Site


def answer(*values):
    rows = [mock.Mock(**{'to_text.return_value': v}) for v in values]
    return mock.patch('dns.resolver.Resolver.query', return_value=rows)


@pytest.mark.parametrize('values, expected, ok', [
    (['192.0.2.1'], None, True),
    (['192.0.2.1', '192.0.2.2'], '192.0.2.2', True),
    (['192.0.2.11'], '192.0.2.1', False),
    (['10 Mail.example.com.'], '10 mail.example.com', True),
    (['"v=spf1 -all"'], 'v=spf1 -all', True),
])
def test_values(values, expected, ok):
    with answer(*values):
        result = check_dns('example.com', 'A', expected)
    assert result['ok'] is ok
    assert result['error'] == (None if ok else 'A record is different')


@pytest.mark.parametrize('error, text', [
    (dns.resolver.NXDOMAIN, 'name does not exist'),
    (dns.resolver.NoNameservers, 'NoNameservers'),
    (dns.exception.Timeout, 'timeout'),
])
def test_errors(error, text):
    with mock.patch('dns.resolver.Resolver.query', side_effect=error):
        assert check_dns('example.com') == {'ok': False, 'ms': None,
                                            'error': text}


def test_check_site():
    site = Site(kind='dns', url='example.com', record='MX',
                expect_status='200',
                expect_text='10 m.example.com')
    with answer('10 m.example.com.') as query:
        assert checks.check_site(site.target())['ok'] is True
    assert query.call_args[0] == ('example.com', 'MX')
