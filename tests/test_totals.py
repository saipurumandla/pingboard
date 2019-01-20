import time
from datetime import date, datetime, timedelta

import pytest

from pingboard import store, totals
from pingboard.models import Check, DailyTotal, Site, db

TODAY = date(2019, 1, 20)


@pytest.fixture(autouse=True)
def zone(monkeypatch):
    monkeypatch.setenv('TZ', 'America/New_York')
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


@pytest.fixture
def site(database):
    site = Site(name='a', url='http://a/')
    store.save_site(site)
    return site


def add(site, at, ok=True, ms=10):
    db.session.add(Check(site_id=site.id, at=at, ok=ok, ms=ms))
    db.session.commit()


def rows():
    return [(str(t.day), t.checks, t.failed, t.avg_ms)
            for t in DailyTotal.query.order_by(DailyTotal.day)]


def test_totals_use_local_day(site):
    # midnight in New York is 05:00 UTC
    add(site, datetime(2019, 1, 18, 4, 59), ms=20)
    add(site, datetime(2019, 1, 18, 5, 0), ms=30)
    add(site, datetime(2019, 1, 18, 6, 0), ok=False, ms=None)
    add(site, datetime(2019, 1, 20, 5, 0))
    expected = [('2019-01-17', 1, 0, 20), ('2019-01-18', 2, 1, 30)]
    for _ in range(2):
        totals.run({}, TODAY)
        assert rows() == expected


def test_next_day(site):
    add(site, datetime(2019, 1, 19, 12, 0))
    totals.run({}, TODAY)
    add(site, datetime(2019, 1, 20, 12, 0), ok=False, ms=None)
    totals.run({}, TODAY + timedelta(days=1))
    assert rows() == [('2019-01-19', 1, 0, 10), ('2019-01-20', 1, 1, None)]


def test_old_checks_are_deleted(site, monkeypatch):
    monkeypatch.setattr(totals, 'DELETE_STEP', 2)
    for day in range(1, 8):
        add(site, datetime(2018, 12, day, 12, 0))
    add(site, datetime(2018, 12, 20, 12, 0))
    totals.run({'keep_days': 31}, TODAY)
    assert [str(c.at.date()) for c in Check.query] == ['2018-12-20']
    assert len(rows()) == 8


def test_uptime_year(site):
    assert totals.uptime_year(site.id, TODAY) is None
    for at, ok in ((datetime(2018, 1, 10), False),
                   (datetime(2018, 12, 1), True),
                   (datetime(2018, 12, 2), False),
                   (datetime(2019, 1, 20, 12, 0), True),
                   (datetime(2019, 1, 20, 13, 0), True)):
        add(site, at, ok)
    totals.run({}, TODAY)
    assert totals.uptime_year(site.id, TODAY) == 75.0
