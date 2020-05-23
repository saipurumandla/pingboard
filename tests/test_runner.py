import threading
import time
from datetime import datetime, timedelta
from unittest import mock

import pytest
from flask.logging import default_handler

from pingboard import runner, store
from pingboard.alerts.error import AlertError
from pingboard.models import Check, Maintenance, Site, db, utc_now

OK = {'ok': True, 'status_code': 200, 'ms': 12, 'error': None}
DOWN = {'ok': False, 'status_code': None, 'ms': None, 'error': 'timeout'}


class TestAlerts:

    @pytest.fixture(autouse=True)
    def prepare(self, database):
        store.save_site(Site(name='a', url='http://a/'))
        self.conf = {'mail': {'to': ['y@example.com']}}

    def run(self, *results, **errors):
        sent = []

        def send(name):
            def sender(conf, subject, body):
                if name in errors:
                    raise AlertError('refusé')
                sent.append(subject if len(self.conf) == 1 else
                            name + ' ' + subject)
            return sender

        with mock.patch('pingboard.runner.check_twice', side_effect=results), \
                mock.patch('pingboard.alerts.mail.send', send('mail')), \
                mock.patch('pingboard.alerts.slack.send', send('slack')):
            for _ in results:
                list(runner.run(self.conf, store.active_sites()))
        return sent

    def test_one_failure_is_silent(self):
        assert self.run(OK, DOWN, OK) == []

    def test_one_alert_for_one_outage(self):
        assert self.run(DOWN, DOWN, DOWN, DOWN, OK, OK) == (
            ['a is down', 'a is back'])

    def test_new_outage_new_alert(self):
        assert self.run(DOWN, DOWN, OK, DOWN, DOWN) == (
            ['a is down', 'a is back', 'a is down'])

    def test_mail_server_down(self):
        assert self.run(DOWN, DOWN, DOWN, mail='down') == []
        assert Check.query.count() == 3
        assert self.run(DOWN) == ['a is down']
        assert self.run(OK, mail='down') == []
        assert self.run(OK, OK) == ['a is back']

    def test_one_channel_is_broken(self):
        self.conf['slack'] = {'webhook': 'http://slack/'}
        assert self.run(DOWN, DOWN, mail='down') == ['slack a is down']
        assert self.run(DOWN) == ['mail a is down']

    def test_site_chooses_its_alerts(self):
        self.conf['slack'] = {'webhook': 'http://slack/'}
        Site.query.first().alert_mail = False
        assert self.run(DOWN, DOWN) == ['slack a is down']

    def test_no_alerts_in_maintenance(self):
        store.plan_maintenance(1, '', 1)
        assert self.run(DOWN, DOWN, OK, DOWN, DOWN) == []
        Maintenance.query.first().ends_at = utc_now()
        assert self.run(DOWN, OK) == ['a is down', 'a is back']

    def test_one_warning_for_one_certificate(self):
        good = dict(OK, cert_end=utc_now() + timedelta(days=20))
        soon = dict(OK, cert_end=utc_now() + timedelta(days=10))
        assert self.run(good, soon, soon, mail='down') == []
        assert self.run(soon, soon, DOWN, soon) == (
            ['a: certificate ends soon'])
        soon = dict(OK, cert_end=utc_now() + timedelta(days=12))
        assert self.run(good, soon) == ['a: certificate ends soon']

    def test_no_mail_config(self):
        self.conf.clear()
        assert self.run(DOWN, DOWN) == []

    def test_no_back_alert_after_pause(self):
        assert self.run(DOWN, DOWN) == ['a is down']
        site = Site.query.first()
        store.pause_site(site, True)
        store.pause_site(site, False)
        assert self.run(OK, DOWN, DOWN) == ['a is down']

    def test_paused_site_is_not_checked(self):
        Site.query.first().paused = True
        with mock.patch('pingboard.runner.check_twice') as check:
            list(runner.run(self.conf, store.active_sites()))
        assert check.called is False


def test_checks_run_at_the_same_time(database):
    for name in 'abc':
        store.save_site(Site(name=name, url=f'http://{name}/'))
    # nobody gets over it until all three are there
    barrier = threading.Barrier(3, timeout=10)

    def check(target, allow_private):
        barrier.wait()
        return OK

    with mock.patch('pingboard.runner.check_twice', check):
        result = list(runner.run({}, store.active_sites()))
    assert sorted(site.name for site, last in result) == ['a', 'b', 'c']
    assert Check.query.count() == 3


def test_lanes():
    sites = [Site(kind=kind, url=url) for kind, url in (
        ('http', 'http://a.com/1'), ('http', 'https://u:p@A.com:81/'),
        ('tcp', 'a.com:25'), ('dns', 'a.com'), ('tcp', '[::1]:25'),
        ('http', 'http://[bad/'), ('http', 'http://b.com'))]
    assert [site.host() for site in sites] == [
        'a.com', 'a.com', 'a.com', 'a.com', '::1', None, 'b.com']
    lanes = [[site.url for site in lane] for lane in runner.make_lanes(sites)]
    assert lanes == [['http://a.com/1', 'a.com:25'],
                     ['https://u:p@A.com:81/', 'a.com'], ['[::1]:25'],
                     ['http://[bad/'], ['http://b.com']]


def test_error_in_thread_is_not_hidden(database):
    store.save_site(Site(name='a', url='http://a/'))
    with mock.patch('pingboard.runner.check_twice', side_effect=KeyError):
        pytest.raises(KeyError, list, runner.run({}, store.active_sites()))


def test_log_is_utc_and_unicode(app, database, capsys, monkeypatch):
    monkeypatch.setattr(app.logger, 'handlers', [default_handler])
    monkeypatch.setattr(time, 'time', lambda: 0)
    runner.setup_log()
    app.logger.warning('%s is down', 'café')
    err = capsys.readouterr()[1]
    assert err == '1970-01-01 00:00:00 UTC WARNING café is down\n'


class TestDueSites:

    def test_due_sites(self, database):
        now = datetime(2016, 10, 7, 12, 0, 0)
        for name, interval, seconds in (('a', 5, 299), ('b', 5, 240),
                                        ('c', 1, 58), ('d', 60, 600)):
            site = Site(name=name, url='http://a/', interval=interval)
            store.save_site(site)
            db.session.add(Check(site_id=site.id, ok=True,
                                 at=now - timedelta(seconds=seconds)))
        store.save_site(Site(name='new', url='http://a/'))
        store.save_site(Site(name='paused', url='http://a/', paused=True))
        assert [site.name for site in runner.due_sites(now)] == (
            ['a', 'c', 'new'])


def test_second_run_does_not_get_lock(tmpdir):
    path = str(tmpdir.join('x.lock'))
    first = runner.lock(path)
    assert first is not None
    assert runner.lock(path) is None
    first.close()
    assert runner.lock(path) is not None
