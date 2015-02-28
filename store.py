import calendar
import sqlite3
from datetime import datetime

SCHEMA = '''
create table if not exists sites (
    id integer primary key,
    name text not null unique,
    url text not null,
    alerted integer not null default 0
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


def to_local(at):
    utc = datetime.strptime(at, '%Y-%m-%d %H:%M:%S')
    return datetime.fromtimestamp(calendar.timegm(utc.timetuple()))


def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    columns = [row['name'] for row in db.execute('pragma table_info(sites)')]
    if 'alerted' not in columns:
        db.execute('alter table sites '
                   'add column alerted integer not null default 0')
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
    return at


def fails_in_row(db, site):
    row = db.execute('select count(*) from checks where site_id = ? and id > '
                     '(select coalesce(max(id), 0) from checks '
                     'where site_id = ? and ok = 1)', (site, site)).fetchone()
    return row[0]


def is_alerted(db, site):
    row = db.execute('select alerted from sites where id = ?',
                     (site,)).fetchone()
    return bool(row['alerted'])


def set_alerted(db, site, value):
    with db:
        db.execute('update sites set alerted = ? where id = ?', (value, site))


def last_checks(db, count):
    for site in db.execute('select * from sites order by name').fetchall():
        yield site, db.execute('select * from checks where site_id = ? '
                               'order by id desc limit ?',
                               (site['id'], count)).fetchall()


def current_status(db):
    return db.execute(
        'select sites.id, sites.name, sites.url, checks.at, checks.ok, '
        'checks.ms, checks.error from sites left join checks on checks.id = '
        '(select max(id) from checks where site_id = sites.id) '
        'order by sites.name').fetchall()


def get_site(db, site):
    return db.execute('select * from sites where id = ?', (site,)).fetchone()


def history(db, site, before=None, limit=100):
    sql = 'select * from checks where site_id = ?'
    args = [site]
    if before:
        sql += ' and id < ?'
        args.append(before)
    return db.execute(sql + ' order by id desc limit ?',
                      args + [limit]).fetchall()
