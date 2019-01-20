from datetime import datetime, time, timedelta

from sqlalchemy import func

from pingboard.models import Check, DailyTotal, Site, db
from pingboard.store import ok_count, percent, to_utc

KEEP_DAYS = 90
DELETE_STEP = 5000


def day_start(day):
    return to_utc(datetime.combine(day, time.min))


def run(conf, today=None):
    today = today or datetime.now().date()
    old = today - timedelta(days=conf.get('keep_days', KEEP_DAYS))
    for site in Site.query.all():
        save_totals(site.id, today)
        delete_checks(site.id, old)


def save_totals(site_id, today):
    last = db.session.query(func.max(DailyTotal.day)).filter_by(
        site_id=site_id).scalar()
    query = checks_of(site_id).filter(Check.at < day_start(today))
    if last:
        query = query.filter(Check.at >= day_start(last + timedelta(days=1)))
    day = func.date(Check.at, 'localtime')
    for name, ok, count, ms in query.with_entities(
            day, ok_count, func.count(), func.avg(Check.ms)).group_by(day):
        db.session.add(DailyTotal(
            site_id=site_id, day=datetime.strptime(name, '%Y-%m-%d').date(),
            checks=count, failed=count - ok,
            avg_ms=None if ms is None else round(ms)))
    db.session.commit()


def delete_checks(site_id, day):
    old = checks_of(site_id).filter(Check.at < day_start(day))
    while True:
        # small steps, so the checks do not wait for the database
        ids = [row.id for row in
               old.with_entities(Check.id).limit(DELETE_STEP)]
        if not ids:
            break
        Check.query.filter(Check.site_id == site_id, Check.id >= min(ids),
                           Check.id <= max(ids),
                           Check.at < day_start(day)).delete(
            synchronize_session=False)
        db.session.commit()


def checks_of(site_id):
    return Check.query.filter(Check.site_id == site_id)


def uptime_year(site_id, today=None):
    today = today or datetime.now().date()
    checks, failed, last = db.session.query(
        func.sum(DailyTotal.checks), func.sum(DailyTotal.failed),
        func.max(DailyTotal.day)).filter(
        DailyTotal.site_id == site_id,
        DailyTotal.day > today - timedelta(days=365)).one()
    if not checks:
        return None
    # newer days have no total yet
    ok, count = checks_of(site_id).filter(
        Check.at >= day_start(last + timedelta(days=1))).with_entities(
        ok_count, func.count()).one()
    return percent(checks - failed + (ok or 0), checks + count)
