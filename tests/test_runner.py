import os
import shutil
import socket
import tempfile
from datetime import datetime, timedelta

import mock
from nose.tools import eq_

from pingboard import runner, store
from pingboard.models import Check, Site, db
from tests.base import DbTest

OK = {'ok': True, 'status_code': 200, 'ms': 12, 'error': None}
DOWN = {'ok': False, 'status_code': None, 'ms': None, 'error': 'timeout'}


class TestAlerts(DbTest):

    def setup(self):
        super(TestAlerts, self).setup()
        store.save_site(Site(name='a', url='http://a/'))
        self.conf = {'mail': {'from': 'x@example.com',
                              'to': ['y@example.com']}}

    def run(self, *results):
        sent = []
        with mock.patch('pingboard.runner.check', side_effect=results):
            with mock.patch('pingboard.runner.alerts') as alerts:
                alerts.site_down.side_effect = lambda *a: sent.append('down')
                alerts.site_up.side_effect = lambda *a: sent.append('up')
                for _ in results:
                    list(runner.run(self.conf, store.active_sites()))
        return sent

    def test_one_failure_is_silent(self):
        eq_(self.run(OK, DOWN, OK), [])

    def test_one_alert_for_one_outage(self):
        eq_(self.run(DOWN, DOWN, DOWN, DOWN, OK, OK), ['down', 'up'])

    def test_new_outage_new_alert(self):
        eq_(self.run(DOWN, DOWN, OK, DOWN, DOWN),
            ['down', 'up', 'down'])

    def test_mail_server_down(self):
        with mock.patch('pingboard.runner.check', return_value=DOWN):
            with mock.patch('pingboard.runner.alerts.site_down',
                            side_effect=socket.error('refused')):
                list(runner.run(self.conf, store.active_sites()))
                list(runner.run(self.conf, store.active_sites()))
        eq_(Check.query.count(), 2)
        eq_(self.run(DOWN), ['down'])

    def test_no_mail_config(self):
        del self.conf['mail']
        eq_(self.run(DOWN, DOWN), [])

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
