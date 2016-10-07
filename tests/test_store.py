# coding: utf-8
import os
import time
from datetime import date, datetime

import mock
from nose.tools import eq_, assert_raises

from pingboard import store
from pingboard.models import Check, Site, db
from tests.base import DbTest

OK = {'ok': True, 'status_code': 200, 'ms': 12, 'error': None}
DOWN = {'ok': False, 'status_code': None, 'ms': None, 'error': 'timeout'}


class TestStore(DbTest):

    def add(self, name, url='http://a/'):
        site = Site(name=name, url=url)
        store.save_site(site)
        return site

    def test_same_name_is_refused(self):
        self.add('a')
        assert_raises(ValueError, self.add, 'a', 'http://b/')
        eq_(Site.query.count(), 1)

    def test_import_updates_and_pauses(self):
        first = self.add(u'café').id
        self.add('old')
        paused = store.import_sites([{'name': u'café', 'url': 'http://b/'},
                                     {'name': 'new', 'url': 'http://n/'}])
        eq_(paused, ['old'])
        eq_([(s.name, s.url) for s in store.active_sites()],
            [(u'café', 'http://b/'), ('new', 'http://n/')])
        eq_(store.active_sites()[0].id, first)

    def test_fails_in_row(self):
        site = self.add('a')
        other = self.add('b')
        eq_(store.fails_in_row(site.id), 0)
        for result, expected in ((DOWN, 1), (DOWN, 2), (OK, 0), (DOWN, 1)):
            store.save_check(site, result)
            store.save_check(other, OK)
            eq_(store.fails_in_row(site.id), expected)

    def test_last_checks_newest_first(self):
        site = self.add('a')
        for result in (OK, OK, DOWN):
            store.save_check(site, result)
        (row, checks), = store.last_checks(2)
        eq_(row.name, 'a')
        eq_([c.ok for c in checks], [False, True])

    def test_uptime(self):
        site = self.add('a')
        eq_(store.uptime(site.id, 7), None)
        for result in (OK, OK, DOWN):
            store.save_check(site, result)
        eq_(store.uptime(site.id, 7), 66.66)

    def test_day_without_checks_has_no_percent(self):
        site = self.add('a')
        eq_(store.uptime_by_day(site.id, 30, date(2015, 5, 10)), [])
        for day, ok in ((6, True), (6, False), (8, True)):
            db.session.add(Check(site_id=site.id, ok=ok,
                                 at=datetime(2015, 5, day, 12, 0)))
        eq_(store.uptime_by_day(site.id, 30, date(2015, 5, 10)),
            [('2015-05-10', None), ('2015-05-09', None), ('2015-05-08', 100),
             ('2015-05-07', None), ('2015-05-06', 50)])
        eq_(store.uptime_by_day(site.id, 3, date(2015, 5, 10)),
            [('2015-05-10', None), ('2015-05-09', None),
             ('2015-05-08', 100)])


def test_clean_site():
    eq_(store.clean_site(' a\n b ', ' HTTP://a/ '), ('a b', 'HTTP://a/'))
    for name, url in (('', 'http://a/'), ('a', ''), ('a', 'a.com'),
                      ('a', 'javascript:alert(1)'), (None, None),
                      ('a' * 101, 'http://a/')):
        assert_raises(ValueError, store.clean_site, name, url)


def test_to_local():
    with mock.patch.dict(os.environ, TZ='Asia/Tokyo'):
        time.tzset()
        eq_(str(store.to_local(datetime(2014, 11, 22, 20, 0))),
            '2014-11-23 05:00:00')
    time.tzset()


def test_percent():
    eq_(store.percent(None, 0), None)
    eq_(store.percent(0, 4), 0)
    eq_(store.percent(4, 4), 100)
    eq_(store.percent(99999, 100000), 99.99)


def test_state():
    now = datetime(2015, 12, 20, 12, 0)
    site = Site(paused=False, interval=5)
    at = datetime(2015, 12, 20, 11, 55)
    eq_(site.state(Check(ok=True, at=at), now), 'up')
    eq_(site.state(Check(ok=False, at=at), now), 'down')
    eq_(site.state(None, now), 'unknown')
    eq_(site.state(Check(ok=True, at=datetime(2015, 12, 20, 10, 0)), now),
        'unknown')
    site.interval = 60
    eq_(site.state(Check(ok=True, at=datetime(2015, 12, 20, 10, 0)), now),
        'up')
    eq_(Site(paused=True).state(Check(ok=True, at=at), now), 'paused')
