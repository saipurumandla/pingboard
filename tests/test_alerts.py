# coding: utf-8
import email
import socket
from datetime import datetime
from email.header import decode_header

import mock
import requests
from nose.tools import eq_, assert_raises

from pingboard import alerts
from pingboard.alerts import mail, slack
from pingboard.alerts.error import AlertError
from pingboard.models import Outage, Site

MAIL = {'from': 'ping@example.com', 'to': ['a@example.com', 'b@example.com']}
SLACK = {'webhook': 'https://hooks.example.com/secret'}


def test_text():
    site = Site(name='shop', url='http://a/')
    outage = Outage(started_at=datetime(2017, 2, 18, 10, 0), reason='timeout')
    eq_(alerts.subject(site, 'down'), 'shop is down')
    eq_(alerts.body(site, outage),
        'http://a/\nreason: timeout\ndown from 2017-02-18 10:00:00 UTC')
    outage.ended_at = datetime(2017, 2, 18, 10, 30)
    eq_(alerts.subject(site, 'up'), 'shop is back')
    assert alerts.body(site, outage).endswith(
        'ok again at 2017-02-18 10:30:00 UTC, after 30 min')


@mock.patch('pingboard.alerts.mail.smtplib.SMTP')
def test_mail(smtp):
    mail.send(MAIL, u'café is down', u'http://a/é')
    sender, to, text = smtp.return_value.sendmail.call_args[0]
    eq_(sender, 'ping@example.com')
    eq_(to, ['a@example.com', 'b@example.com'])
    msg = email.message_from_string(text)
    eq_(decode_header(msg['Subject']), [('café is down', 'utf-8')])
    eq_(msg.get_payload(decode=True), 'http://a/é')
    assert not smtp.return_value.login.called


@mock.patch('pingboard.alerts.mail.smtplib.SMTP')
def test_tls_and_login(smtp):
    conf = dict(MAIL, host='mail', port=587, tls=True, user='u', password='p')
    mail.send(conf, 'a', 'b')
    eq_(smtp.call_args[0], ('mail', 587))
    eq_([c[0] for c in smtp.return_value.method_calls],
        ['starttls', 'login', 'sendmail', 'close'])


@mock.patch('pingboard.alerts.mail.smtplib.SMTP')
def test_newline_in_subject(smtp):
    mail.send(MAIL, 'a\nBcc: x@example.com', 'text')
    msg = email.message_from_string(
        smtp.return_value.sendmail.call_args[0][2])
    eq_(msg['Bcc'], None)


@mock.patch('pingboard.alerts.mail.smtplib.SMTP')
def test_mail_error(smtp):
    smtp.return_value.sendmail.side_effect = socket.error
    assert_raises(AlertError, mail.send, MAIL, 'a', 'b')
    eq_(smtp.return_value.close.call_count, 1)


@mock.patch('pingboard.alerts.slack.requests.post')
def test_slack(post):
    post.return_value.status_code = 200
    slack.send(SLACK, 'a <b> is down', 'x & y')
    eq_(post.call_args[0], (SLACK['webhook'],))
    eq_(post.call_args[1]['json'],
        {'text': '*a &lt;b&gt; is down*\nx &amp; y'})


@mock.patch('pingboard.alerts.slack.requests.post')
def test_slack_error_has_no_webhook(post):
    post.side_effect = requests.ConnectionError(SLACK['webhook'])
    with assert_raises(AlertError) as context:
        slack.send(SLACK, 'a', 'b')
    assert 'secret' not in str(context.exception)
    post.side_effect = None
    post.return_value.status_code = 404
    assert_raises(AlertError, slack.send, SLACK, 'a', 'b')
