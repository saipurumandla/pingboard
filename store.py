import sqlite3
from datetime import datetime

SCHEMA = '''
create table if not exists sites (
    id integer primary key,
    name text not null unique,
    url text not null
);
create table if not exists checks (
    id integer primary key,
    site_id integer not null references sites(id),
    at text not null,
    ok integer not null,
    status_code integer,
    ms integer,
    error text
);
'''


def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


def site_id(db, name, url):
    row = db.execute('select id, url from sites where name = ?',
                     (name,)).fetchone()
    with db:
        if row is None:
            return db.execute('insert into sites (name, url) values (?, ?)',
                              (name, url)).lastrowid
        if row['url'] != url:
            db.execute('update sites set url = ? where id = ?',
                       (url, row['id']))
    return row['id']


def save_check(db, site, result):
    # always utc
    at = datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')
    with db:
        db.execute('insert into checks (site_id, at, ok, status_code, ms, '
                   'error) values (?, ?, ?, ?, ?, ?)',
                   (site, at, result['ok'], result['status_code'],
                    result['ms'], result['error']))
