import calendar
import sqlite3
from datetime import datetime, timedelta

SCHEMA = '''
create table if not exists sites (
    id integer primary key,
    name text not null unique,
    url text not null,
    alerted integer not null default 0,
    paused integer not null default 0,
    public integer not null default 0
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

TIME_FORMAT = '%Y-%m-%d %H:%M:%S'
OLD_AFTER = timedelta(hours=1)


def to_local(at):
    utc = datetime.strptime(at, TIME_FORMAT)
    return datetime.fromtimestamp(calendar.timegm(utc.timetuple()))


def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    columns = [row['name'] for row in db.execute('pragma table_info(sites)')]
    for name in ('alerted', 'paused', 'public'):
        if name not in columns:
            db.execute('alter table sites add column %s integer '
                       'not null default 0' % name)
    return db


def clean_site(name, url):
    if not isinstance(name, basestring) or not name.strip():
        raise ValueError('name is missing')
    if not isinstance(url, basestring) or not url.strip():
        raise ValueError('url is missing')
    url = url.strip()
    if not url.lower().startswith(('http://', 'https://')):
        raise ValueError('url must start with http or https')
    name = ' '.join(name.split())
    if len(name) > 100 or len(url) > 500:
        raise ValueError('name or url is too long')
    return name, url


def add_site(db, name, url, public=False):
    try:
        with db:
            return db.execute('insert into sites (name, url, public) '
                              'values (?, ?, ?)',
                              (name, url, public)).lastrowid
    except sqlite3.IntegrityError:
        raise ValueError('name is already used')


def edit_site(db, site, name, url, public):
    try:
        with db:
            db.execute('update sites set name = ?, url = ?, public = ? '
                       'where id = ?', (name, url, public, site))
    except sqlite3.IntegrityError:
        raise ValueError('name is already used')


def set_paused(db, site, value):
    with db:
        db.execute('update sites set paused = ? where id = ?', (value, site))


def active_sites(db):
    return db.execute('select * from sites where paused = 0 '
                      'order by name').fetchall()


def import_sites(db, sites):
    names = [site['name'] for site in sites]
    paused = []
    with db:
        for site in sites:
            found = db.execute('update sites set url = ?, paused = 0 '
                               'where name = ?', (site['url'], site['name']))
            if not found.rowcount:
                db.execute('insert into sites (name, url) values (?, ?)',
                           (site['name'], site['url']))
        for row in active_sites(db):
            if row['name'] not in names:
                db.execute('update sites set paused = 1 where id = ?',
                           (row['id'],))
                paused.append(row['name'])
    return paused


def save_check(db, site, result):
    # always utc
    at = datetime.utcnow().strftime(TIME_FORMAT)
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
        'select sites.id, sites.name, sites.paused, sites.public, '
        'checks.at, checks.ok, checks.ms, checks.error from sites left join checks on checks.id = '
        '(select max(id) from checks where site_id = sites.id) '
        'order by sites.name').fetchall()


def state(site, now=None):
    if site['paused']:
        return 'paused'
    if site['at'] is None:
        return 'unknown'
    now = now or datetime.utcnow()
    # cron can be dead, old result says nothing about now
    if now - datetime.strptime(site['at'], TIME_FORMAT) > OLD_AFTER:
        return 'unknown'
    return 'up' if site['ok'] else 'down'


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


def percent(ok, total):
    if not total:
        return None
    # cut, not round, so 99.999 is not shown as 100
    return ok * 10000 // total / 100.0


def uptime(db, site, days):
    since = datetime.utcnow() - timedelta(days=days)
    row = db.execute('select sum(ok), count(*) from checks '
                     'where site_id = ? and at >= ?',
                     (site, since.strftime(TIME_FORMAT))).fetchone()
    return percent(row[0], row[1])


def uptime_by_day(db, site, days, today=None):
    today = today or datetime.now().date()
    start = today - timedelta(days=days - 1)
    rows = db.execute("select date(at, 'localtime') as day, sum(ok) as ok, "
                      'count(*) as total from checks where site_id = ? '
                      'and day >= ? group by day order by day',
                      (site, str(start))).fetchall()
    if not rows:
        return []
    values = dict((r['day'], percent(r['ok'], r['total'])) for r in rows)
    result = []
    day = str(today)
    while day >= rows[0]['day']:
        result.append((day, values.get(day)))
        today -= timedelta(days=1)
        day = str(today)
    return result
