import sqlite3

from flask_migrate import upgrade

from pingboard import app, store
from pingboard.models import Site

FIRST_TABLES = """
create table sites (id integer primary key, name text not null unique,
                    url text not null);
create table checks (id integer primary key, site_id integer not null,
                     at text not null, ok integer not null,
                     status_code integer, ms integer, error text);
insert into sites values (1, 'shop', 'http://a/');
insert into checks values (1, 1, '2014-12-20 10:00:00', 1, 200, 5, null);
"""


def test_upgrade_first_database(tmpdir, monkeypatch):
    path = str(tmpdir.join('old.db'))
    db = sqlite3.connect(path)
    db.executescript(FIRST_TABLES)
    db.close()
    monkeypatch.setitem(app.config, 'SQLALCHEMY_DATABASE_URI',
                        'sqlite:///' + path)
    with app.app_context():
        upgrade()
        site = Site.query.one()
        assert (site.name, site.paused, site.public) == ('shop', False, False)
        assert store.history(1)[0].ms == 5
