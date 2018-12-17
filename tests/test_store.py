import os
import time
from datetime import date, datetime, timedelta
from unittest import mock

import pytest

from pingboard import store
from pingboard.models import Check, Outage, Site, db

OK = {'ok': True, 'status_code': 200, 'ms': 12, 'error': None}
DOWN = {'ok': False, 'status_code': None, 'ms': None, 'error': 'timeout'}


@pytest.mark.usefixtures('database')
class TestStore:

    def add(self, name, url='http://a/'):
        site = Site(name=name, url=url)
        store.save_site(site)
        return site

    def test_same_name_is_refused(self):
        self.add('a')
        pytest.raises(ValueError, self.add, 'a', 'http://b/')
        assert Site.query.count() == 1

    def test_import_updates_and_pauses(self):
        first = self.add('café').id
        self.add('old')
        paused = store.import_sites([
            {'name': 'café', 'url': 'http://b/', 'kind': 'http'},
            {'name': 'new', 'url': 'n:25', 'kind': 'tcp'}])
        assert paused == ['old']
        assert [(s.name, s.url) for s in store.active_sites()] == (
            [('café', 'http://b/'), ('new', 'n:25')])
        assert store.active_sites()[0].id == first

    def test_fails_in_row(self):
        site = self.add('a')
        other = self.add('b')
        assert store.fails_in_row(site.id).count() == 0
        for result, expected in ((DOWN, 1), (DOWN, 2), (OK, 0), (DOWN, 1)):
            store.save_check(site, result)
            store.save_check(other, OK)
            assert store.fails_in_row(site.id).count() == expected

    def test_certificate_date(self):
        site = self.add('a', 'https://a/')
        end = datetime(2018, 9, 1)
        store.save_check(site, dict(OK, cert_end=end))
        store.save_check(site, DOWN)
        assert site.cert_end == end
        store.save_check(site, OK)
        assert site.cert_end is None

    def test_outage(self):
        site = self.add('a')
        outages = []
        for minute, result in enumerate((OK, DOWN, OK, DOWN, DOWN, DOWN, OK)):
            last = store.save_check(site, result)
            last.at = datetime(2016, 10, 23, 10, minute)
            store.save_outage(site, last)
            outages.append(len(store.outages(site.id)))
        assert outages == [0, 0, 0, 0, 1, 1, 1]
        outage = store.outages(site.id)[0]
        assert outage.started_at.minute == 3
        assert outage.ended_at.minute == 6
        assert outage.reason == 'timeout'
        assert store.open_outage(site.id) is None

    def test_chart(self):
        site = self.add('a')
        for hour, minute, ms in ((10, 1, 100), (10, 5, 200), (10, 20, None),
                                 (11, 59, 50)):
            db.session.add(Check(site_id=site.id, ok=ms is not None, ms=ms,
                                 at=datetime(2016, 11, 26, hour, minute)))
        data = store.chart(site, now=datetime(2016, 11, 26, 12, 0))
        assert [len(data[k]) for k in ('labels', 'ms', 'failed')] == [96] * 3
        assert data['ms'][-9:] == [150, None] + [None] * 5 + [50, None]
        assert data['failed'][-9:] == [0, 1] + [0] * 7
        site.interval = 60
        data = store.chart(site, now=datetime(2016, 11, 26, 12, 0))
        assert data['ms'][-2:] == [117, None]
        for name, steps in (('week', 84), ('month', 120)):
            data = store.chart(site, name, datetime(2016, 11, 26, 12, 0))
            assert len(data['ms']) == steps
            assert sum(data['failed']) == 1

    def test_pause_ends_the_outage(self):
        site = self.add('a')
        for _ in range(2):
            store.save_outage(site, store.save_check(site, DOWN))
        store.pause_site(site, True)
        assert store.open_outage(site.id) is None

    def test_last_checks_newest_first(self):
        site = self.add('a')
        for result in (OK, OK, DOWN):
            store.save_check(site, result)
        (row, checks), = store.last_checks(2)
        assert row.name == 'a'
        assert [c.ok for c in checks] == [False, True]

    def test_uptime(self):
        site = self.add('a')
        assert store.uptime(site.id, 7) is None
        for result in (OK, OK, DOWN):
            store.save_check(site, result)
        assert store.uptime(site.id, 7) == 66.66

    def test_day_without_checks_has_no_percent(self):
        site = self.add('a')
        assert store.uptime_by_day(site.id, 30, date(2015, 5, 10)) == []
        for day, ok in ((6, True), (6, False), (8, True)):
            db.session.add(Check(site_id=site.id, ok=ok,
                                 at=datetime(2015, 5, day, 12, 0)))
        assert store.uptime_by_day(site.id, 30, date(2015, 5, 10)) == (
            [('2015-05-10', None), ('2015-05-09', None), ('2015-05-08', 100),
             ('2015-05-07', None), ('2015-05-06', 50)])
        assert store.uptime_by_day(site.id, 3, date(2015, 5, 10)) == (
            [('2015-05-10', None), ('2015-05-09', None), ('2015-05-08', 100)])

    def test_state(self):
        now = datetime(2015, 12, 20, 12, 0)
        site = Site(paused=False, interval=5)
        at = datetime(2015, 12, 20, 11, 55)
        old = Check(ok=True, at=datetime(2015, 12, 20, 10, 0))
        assert site.state(Check(ok=True, at=at), now) == 'up'
        assert site.state(Check(ok=False, at=at), now) == 'down'
        assert site.state(None, now) == 'unknown'
        assert site.state(old, now) == 'unknown'
        site.interval = 60
        assert site.state(old, now) == 'up'
        assert Site(paused=True).state(Check(ok=True, at=at), now) == 'paused'

    def test_maintenance(self):
        site = self.add('a')
        store.plan_maintenance(site.id, '2030-05-16T22:00', 2)
        plan, = store.next_maintenance(site.id)
        assert str(store.to_local(plan.starts_at)) == '2030-05-16 22:00:00'
        assert plan.ends_at - plan.starts_at == timedelta(hours=2)
        for minutes, expected in ((-1, False), (0, True), (119, True),
                                  (120, False)):
            now = plan.starts_at + timedelta(minutes=minutes)
            assert site.in_maintenance(now) == expected
        last = Check(ok=False, at=plan.starts_at)
        assert site.state(last, plan.starts_at) == 'maintenance'
        for start in ('tomorrow', '2001-01-01 10:00', '0001-01-01 00:00'):
            pytest.raises(ValueError, store.plan_maintenance, site.id, start,
                          1)


def test_clean_site():
    assert store.clean_site(' a\n b ', ' HTTP://a/ ') == ('a b', 'HTTP://a/')
    for name, url in (('', 'http://a/'), ('a', ''), ('a', 'a.com'),
                      ('a', 'javascript:alert(1)'), (None, None),
                      ('a' * 101, 'http://a/')):
        pytest.raises(ValueError, store.clean_site, name, url)


def test_clean_port():
    for url in ('mail.example.com:25', '10.0.0.5:1', '[::1]:65535'):
        assert store.clean_site('a', url, 'tcp') == ('a', url)
    for url in ('mail', 'mail:', ':25', 'mail:0', 'mail:65536', 'a b:25',
                'http://a:25', '::1:25', 'mail:25/x'):
        pytest.raises(ValueError, store.clean_site, 'a', url, 'tcp')


def test_clean_dns_name():
    for url in ('example.com', '_dmarc.example.com.'):
        assert store.clean_site('a', url, 'dns') == ('a', url)
    for url in ('localhost', 'http://a.com', 'a..com', '.com', 'a.com/x'):
        pytest.raises(ValueError, store.clean_site, 'a', url, 'dns')


def test_clean_codes():
    assert store.clean_codes('') == '200'
    assert store.clean_codes(' 200,401 ,') == '200, 401'
    for text in ('abc', '20', '-200', '200 401', '600', '9' * 40):
        pytest.raises(ValueError, store.clean_codes, text)


def test_to_local():
    with mock.patch.dict(os.environ, TZ='Asia/Tokyo'):
        time.tzset()
        assert str(store.to_local(datetime(2014, 11, 22, 20, 0))) == (
            '2014-11-23 05:00:00')
    time.tzset()


def test_percent():
    assert store.percent(None, 0) is None
    assert store.percent(0, 4) == 0
    assert store.percent(4, 4) == 100
    assert store.percent(99999, 100000) == 99.99


def test_outage_length():
    start = datetime(2016, 10, 23, 10, 0)
    for end, text in ((datetime(2016, 10, 23, 10, 9, 59), '9 min'),
                      (datetime(2016, 10, 23, 12, 5), '2 h 5 min'),
                      (datetime(2016, 10, 25, 11, 0), '2 d 1 h')):
        assert Outage(started_at=start, ended_at=end).length() == text
    assert Outage(started_at=start).length(datetime(2016, 10, 23, 10, 1)) == (
        '1 min')
