# coding: utf-8
import os
import shutil
import sqlite3
import tempfile
import time
from datetime import date, datetime

import mock
from nose.tools import eq_, assert_raises

import store

OK = {'ok': True, 'status_code': 200, 'ms': 12, 'error': None}
DOWN = {'ok': False, 'status_code': None, 'ms': None, 'error': 'timeout'}


def test_same_name_is_refused():
    db = store.connect(':memory:')
    store.add_site(db, 'a', 'http://a/')
    assert_raises(ValueError, store.add_site, db, 'a', 'http://b/')


def test_clean_site():
    eq_(store.clean_site(' a\n b ', ' HTTP://a/ '), ('a b', 'HTTP://a/'))
    for name, url in (('', 'http://a/'), ('a', ''), ('a', 'a.com'),
                      ('a', 'javascript:alert(1)'), (None, None),
                      ('a' * 101, 'http://a/')):
        assert_raises(ValueError, store.clean_site, name, url)


def test_import_updates_and_pauses():
    db = store.connect(':memory:')
    first = store.add_site(db, u'café', 'http://a/')
    store.add_site(db, 'old', 'http://old/')
    paused = store.import_sites(db, [{'name': u'café', 'url': 'http://b/'},
                                     {'name': 'new', 'url': 'http://n/'}])
    eq_(paused, ['old'])
    eq_([(s['name'], s['url']) for s in store.active_sites(db)],
        [(u'café', 'http://b/'), ('new', 'http://n/')])
    eq_(store.active_sites(db)[0]['id'], first)


def test_fails_in_row():
    db = store.connect(':memory:')
    site = store.add_site(db, 'a', 'http://a/')
    other = store.add_site(db, 'b', 'http://b/')
    eq_(store.fails_in_row(db, site), 0)
    for result, expected in ((DOWN, 1), (DOWN, 2), (OK, 0), (DOWN, 1)):
        store.save_check(db, site, result)
        store.save_check(db, other, OK)
        eq_(store.fails_in_row(db, site), expected)


def test_last_checks_newest_first():
    db = store.connect(':memory:')
    site = store.add_site(db, 'a', 'http://a/')
    for result in (OK, OK, DOWN):
        store.save_check(db, site, result)
    (row, checks), = store.last_checks(db, 2)
    eq_(row['name'], 'a')
    eq_([c['ok'] for c in checks], [0, 1])


def test_old_database_gets_alerted_column():
    folder = tempfile.mkdtemp()
    try:
        path = os.path.join(folder, 'old.db')
        old = sqlite3.connect(path)
        old.execute('create table sites (id integer primary key, '
                    'name text not null unique, url text not null)')
        old.execute("insert into sites (name, url) values ('a', 'http://a/')")
        old.commit()
        old.close()
        eq_(store.is_alerted(store.connect(path), 1), False)
    finally:
        shutil.rmtree(folder)


def test_to_local():
    with mock.patch.dict(os.environ, TZ='Asia/Tokyo'):
        time.tzset()
        eq_(str(store.to_local('2014-11-22 20:00:00')),
            '2014-11-23 05:00:00')
    time.tzset()


def test_percent():
    eq_(store.percent(None, 0), None)
    eq_(store.percent(0, 4), 0)
    eq_(store.percent(4, 4), 100)
    eq_(store.percent(99999, 100000), 99.99)


def test_day_without_checks_has_no_percent():
    db = store.connect(':memory:')
    site = store.add_site(db, 'a', 'http://a/')
    eq_(store.uptime_by_day(db, site, 30, date(2015, 5, 10)), [])
    for at, ok in (('2015-05-06', 1), ('2015-05-06', 0), ('2015-05-08', 1)):
        db.execute('insert into checks (site_id, at, ok) values (?, ?, ?)',
                   (site, at + ' 12:00:00', ok))
    eq_(store.uptime_by_day(db, site, 30, date(2015, 5, 10)),
        [('2015-05-10', None), ('2015-05-09', None), ('2015-05-08', 100),
         ('2015-05-07', None), ('2015-05-06', 50)])
    eq_(store.uptime_by_day(db, site, 3, date(2015, 5, 10)),
        [('2015-05-10', None), ('2015-05-09', None), ('2015-05-08', 100)])


def test_state():
    now = datetime(2015, 12, 20, 12, 0)
    site = {'paused': 0, 'at': '2015-12-20 11:55:00', 'ok': 1}
    eq_(store.state(site, now), 'up')
    eq_(store.state(dict(site, ok=0), now), 'down')
    eq_(store.state(dict(site, at=None), now), 'unknown')
    eq_(store.state(dict(site, at='2015-12-20 10:00:00'), now), 'unknown')
    eq_(store.state(dict(site, paused=1), now), 'paused')
