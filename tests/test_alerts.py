# coding: utf-8
import email
import json
import smtplib
import socket
from datetime import datetime
from email.header import decode_header

import mock
import pytest
import requests
import responses

from pingboard import alerts
from pingboard.alerts import mail, slack
from pingboard.alerts.error import AlertError
from pingboard.models import Outage, Site

MAIL = {'from': 'ping@example.com', 'to': ['a@example.com', 'b@example.com']}
SLACK = {'webhook': 'https://hooks.example.com/secret'}


def test_text():
    site = Site(name='shop', url='http://a/')
    outage = Outage(started_at=datetime(2017, 2, 18, 10, 0), reason='timeout')
    assert alerts.subject(site, 'down') == 'shop is down'
    assert alerts.body(site, outage) == (
        'http://a/\nreason: timeout\ndown from 2017-02-18 10:00:00 UTC')
    outage.ended_at = datetime(2017, 2, 18, 10, 30)
    assert alerts.subject(site, 'up') == 'shop is back'
    assert alerts.body(site, outage).endswith(
        'ok again at 2017-02-18 10:30:00 UTC, after 30 min')


@mock.patch('pingboard.alerts.mail.smtplib.SMTP')
def test_mail(smtp):
    mail.send(MAIL, u'café is down', u'http://a/é')
    sender, to, text = smtp.return_value.sendmail.call_args[0]
    assert sender == 'ping@example.com'
    assert to == ['a@example.com', 'b@example.com']
    msg = email.message_from_string(text)
    assert decode_header(msg['Subject']) == (
        [(u'café is down'.encode('utf-8'), 'utf-8')])
    assert msg.get_payload(decode=True).decode('utf-8') == u'http://a/é'
    assert not smtp.return_value.login.called


@mock.patch('pingboard.alerts.mail.smtplib.SMTP')
def test_unicode_in_addresses(smtp):
    mail.send({'from': u'Café <a@b.c>', 'to': [u'Café <x@y.z>', 'q@y.z']},
              'a is down', 'b')
    sender, to, text = smtp.return_value.sendmail.call_args[0]
    assert (sender, to) == ('a@b.c', ['x@y.z', 'q@y.z'])
    msg = email.message_from_string(text)
    assert msg['From'] == '=?utf-8?b?Q2Fmw6k=?= <a@b.c>'
    assert msg['To'] == '=?utf-8?b?Q2Fmw6k=?= <x@y.z>, q@y.z'
    assert msg['Subject'] == 'a is down'


@mock.patch('pingboard.alerts.mail.smtplib.SMTP')
def test_long_subject_is_split(smtp):
    mail.send(MAIL, u'é' * 100, 'b')
    text = smtp.return_value.sendmail.call_args[0][2]
    assert max(len(line) for line in text.splitlines()) < 80


@mock.patch('pingboard.alerts.mail.smtplib.SMTP')
def test_unicode_in_error(smtp):
    error = smtplib.SMTPDataError(550, u'non accepté'.encode('utf-8'))
    smtp.return_value.sendmail.side_effect = error
    with pytest.raises(AlertError) as context:
        mail.send(MAIL, 'a', 'b')
    assert context.value.args[0] == u'550 non accepté'


@mock.patch('pingboard.alerts.mail.smtplib.SMTP')
def test_tls_and_login(smtp):
    conf = dict(MAIL, host='mail', port=587, tls=True, user='u', password='p')
    mail.send(conf, 'a', 'b')
    assert smtp.call_args[0] == ('mail', 587)
    assert [c[0] for c in smtp.return_value.method_calls] == (
        ['starttls', 'login', 'sendmail', 'close'])


@mock.patch('pingboard.alerts.mail.smtplib.SMTP')
def test_newline_in_subject(smtp):
    mail.send(MAIL, 'a\nBcc: x@example.com', 'text')
    msg = email.message_from_string(
        smtp.return_value.sendmail.call_args[0][2])
    assert msg['Bcc'] is None


@mock.patch('pingboard.alerts.mail.smtplib.SMTP')
def test_mail_error(smtp):
    smtp.return_value.sendmail.side_effect = socket.error
    pytest.raises(AlertError, mail.send, MAIL, 'a', 'b')
    assert smtp.return_value.close.call_count == 1


@responses.activate
def test_slack():
    responses.add(responses.POST, SLACK['webhook'], body='ok')
    slack.send(SLACK, 'a <b> is down', 'x & y')
    assert json.loads(responses.calls[0].request.body) == {
        'text': '*a &lt;b&gt; is down*\nx &amp; y'}


@responses.activate
def test_slack_error_has_no_webhook():
    responses.add(responses.POST, SLACK['webhook'],
                  body=requests.ConnectionError(SLACK['webhook']))
    with pytest.raises(AlertError) as context:
        slack.send(SLACK, 'a', 'b')
    assert 'secret' not in str(context.value)


@responses.activate
def test_slack_bad_status():
    responses.add(responses.POST, SLACK['webhook'], status=404)
    pytest.raises(AlertError, slack.send, SLACK, 'a', 'b')
