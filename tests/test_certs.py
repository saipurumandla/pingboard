from datetime import datetime

from pingboard import alerts, certs
from pingboard.models import Site


def test_end_date():
    cert = {'notAfter': 'Sep  1 12:00:00 2018 GMT'}
    assert certs.end_date(cert) == datetime(2018, 9, 1, 12, 0)
    assert certs.end_date({}) is None
    assert certs.end_date(None) is None


def test_days_left():
    end = datetime(2018, 9, 1, 12, 0)
    assert certs.days_left(end, datetime(2018, 8, 18, 12, 0)) == 14
    assert certs.days_left(end, datetime(2018, 8, 18, 12, 1)) == 13
    assert certs.days_left(end, datetime(2018, 9, 2)) == -1


def test_text():
    site = Site(url='https://a/', cert_end=datetime(2001, 1, 1))
    assert alerts.cert_body(site) == (
        'https://a/\ncertificate ends at 2001-01-01 00:00:00 UTC, '
        '0 days left')
