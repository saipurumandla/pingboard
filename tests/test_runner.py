import os
import shutil
import tempfile
from datetime import datetime, timedelta

import mock
from nose.tools import eq_

from pingboard import runner, store
from pingboard.alerts.error import AlertError
from pingboard.models import Check, Site, db, utc_now
from tests.base import DbTest

OK = {'ok': True, 'status_code': 200, 'ms': 12, 'error': None}
DOWN = {'ok': False, 'status_code': None, 'ms': None, 'error': 'timeout'}


class TestAlerts(DbTest):

    def setup(self):
        super(TestAlerts, self).setup()
        store.save_site(Site(name='a', url='http://a/'))
        self.conf = {'mail': {'to': ['y@example.com']}}

    def run(self, *results, **errors):
        sent = []

        def send(name):
            def sender(conf, subject, body):
                if name in errors:
                    raise AlertError('refused')
                sent.append(subject if len(self.conf) == 1 else
                            name + ' ' + subject)
            return sender

        with mock.patch('pingboard.runner.check', side_effect=results), \
                mock.patch('pingboard.alerts.mail.send', send('mail')), \
                mock.patch('pingboard.alerts.slack.send', send('slack')):
            for _ in results:
                list(runner.run(self.conf, store.active_sites()))
        return sent

    def test_one_failure_is_silent(self):
        eq_(self.run(OK, DOWN, OK), [])

    def test_one_alert_for_one_outage(self):
        eq_(self.run(DOWN, DOWN, DOWN, DOWN, OK, OK), ['a is down', 'a is back'])

    def test_new_outage_new_alert(self):
        eq_(self.run(DOWN, DOWN, OK, DOWN, DOWN),
            ['a is down', 'a is back', 'a is down'])

    def test_mail_server_down(self):
        eq_(self.run(DOWN, DOWN, DOWN, mail='down'), [])
        eq_(Check.query.count(), 3)
        eq_(self.run(DOWN), ['a is down'])
        eq_(self.run(OK, mail='down'), [])
        eq_(self.run(OK, OK), ['a is back'])

    def test_one_channel_is_broken(self):
        self.conf['slack'] = {'webhook': 'http://slack/'}
        eq_(self.run(DOWN, DOWN, mail='down'), ['slack a is down'])
        eq_(self.run(DOWN), ['mail a is down'])

    def test_site_chooses_its_alerts(self):
        self.conf['slack'] = {'webhook': 'http://slack/'}
        Site.query.first().alert_mail = False
        eq_(self.run(DOWN, DOWN), ['slack a is down'])

    def test_no_alerts_in_maintenance(self):
        site = Site.query.first()
        site.quiet_until = utc_now() + timedelta(hours=1)
        eq_(self.run(DOWN, DOWN, OK, DOWN, DOWN), [])
        site.quiet_until = utc_now() - timedelta(seconds=1)
        eq_(self.run(DOWN, OK), ['a is down', 'a is back'])

    def test_no_mail_config(self):
        self.conf.clear()
        eq_(self.run(DOWN, DOWN), [])

    def test_no_back_alert_after_pause(self):
        eq_(self.run(DOWN, DOWN), ['a is down'])
        site = Site.query.first()
        store.pause_site(site, True)
        store.pause_site(site, False)
        eq_(self.run(OK, DOWN, DOWN), ['a is down'])

    def test_paused_site_is_not_checked(self):
        Site.query.first().paused = True
        with mock.patch('pingboard.runner.check') as check:
            list(runner.run(self.conf, store.active_sites()))
        eq_(check.called, False)


class TestDueSites(DbTest):

    def test_due_sites(self):
        now = datetime(2016, 10, 7, 12, 0, 0)
        for name, interval, seconds in (('a', 5, 299), ('b', 5, 240),
                                        ('c', 1, 58), ('d', 60, 600)):
            site = Site(name=name, url='http://a/', interval=interval)
            store.save_site(site)
            db.session.add(Check(site_id=site.id, ok=True,
                                 at=now - timedelta(seconds=seconds)))
        store.save_site(Site(name='new', url='http://a/'))
        store.save_site(Site(name='paused', url='http://a/', paused=True))
        eq_([site.name for site in runner.due_sites(now)], ['a', 'c', 'new'])


def test_second_run_does_not_get_lock():
    folder = tempfile.mkdtemp()
    try:
        path = os.path.join(folder, 'x.lock')
        first = runner.lock(path)
        assert first is not None
        eq_(runner.lock(path), None)
        first.close()
        assert runner.lock(path) is not None
    finally:
        shutil.rmtree(folder)
