# coding: utf-8
import email
from datetime import datetime
from email.header import decode_header

import mock
from nose.tools import eq_, assert_raises

from pingboard import alerts
from pingboard.models import Check, Site

CONF = {'from': 'ping@example.com', 'to': ['a@example.com', 'b@example.com']}
SITE = Site(name=u'café', url='http://a/')
AT = datetime(2014, 11, 22, 10, 0)


@mock.patch('pingboard.alerts.smtplib.SMTP')
def test_site_down_mail(smtp):
    alerts.site_down(CONF, SITE, Check(error='timeout', at=AT))
    sender, to, text = smtp.return_value.sendmail.call_args[0]
    eq_(sender, 'ping@example.com')
    eq_(to, ['a@example.com', 'b@example.com'])
    msg = email.message_from_string(text)
    eq_(decode_header(msg['Subject']), [('café is down', 'utf-8')])
    body = msg.get_payload(decode=True)
    assert 'timeout, checked at 2014-11-22 10:00:00 UTC' in body
    assert not smtp.return_value.login.called


@mock.patch('pingboard.alerts.smtplib.SMTP')
def test_tls_and_login(smtp):
    conf = dict(CONF, host='mail', port=587, tls=True, user='u', password='p')
    alerts.site_up(conf, SITE, Check(at=AT))
    eq_(smtp.call_args[0], ('mail', 587))
    eq_([c[0] for c in smtp.return_value.method_calls],
        ['starttls', 'login', 'sendmail', 'close'])


@mock.patch('pingboard.alerts.smtplib.SMTP')
def test_newline_in_subject(smtp):
    alerts.send_mail(CONF, 'a\nBcc: x@example.com', 'text')
    msg = email.message_from_string(
        smtp.return_value.sendmail.call_args[0][2])
    eq_(msg['Bcc'], None)


@mock.patch('pingboard.alerts.smtplib.SMTP')
def test_connection_is_closed_on_error(smtp):
    smtp.return_value.sendmail.side_effect = IOError
    assert_raises(IOError, alerts.send_mail, CONF, 'a', 'b')
    eq_(smtp.return_value.close.call_count, 1)
