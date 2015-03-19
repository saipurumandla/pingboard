# coding: utf-8
import os
import shutil
import sqlite3
import tempfile
import time

import mock
from nose.tools import eq_

import store

OK = {'ok': True, 'status_code': 200, 'ms': 12, 'error': None}
DOWN = {'ok': False, 'status_code': None, 'ms': None, 'error': 'timeout'}


def test_site_id_is_kept_when_url_changes():
    db = store.connect(':memory:')
    first = store.site_id(db, u'café', 'http://a/')
    eq_(store.site_id(db, u'café', 'http://b/'), first)
    eq_(db.execute('select url from sites').fetchall()[0][0], 'http://b/')


def test_fails_in_row():
    db = store.connect(':memory:')
    site = store.site_id(db, 'a', 'http://a/')
    other = store.site_id(db, 'b', 'http://b/')
    eq_(store.fails_in_row(db, site), 0)
    for result, expected in ((DOWN, 1), (DOWN, 2), (OK, 0), (DOWN, 1)):
        store.save_check(db, site, result)
        store.save_check(db, other, OK)
        eq_(store.fails_in_row(db, site), expected)


def test_last_checks_newest_first():
    db = store.connect(':memory:')
    site = store.site_id(db, 'a', 'http://a/')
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
