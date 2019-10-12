import calendar
import time
from datetime import datetime, timedelta

from sqlalchemy import Integer, cast, func
from sqlalchemy.exc import IntegrityError

from pingboard.checks import split_port
from pingboard.dns_check import check_name
from pingboard.models import (KINDS, Check, Maintenance, Outage, SentAlert,
                              Site, db, utc_now)

FAILS_FOR_OUTAGE = 2


def to_local(at):
    return datetime.fromtimestamp(calendar.timegm(at.timetuple()))


def to_utc(local):
    return datetime.utcfromtimestamp(time.mktime(local.timetuple()))


def clean_site(name, url, kind='http'):
    if kind not in KINDS:
        raise ValueError('kind of check is not known')
    if not isinstance(name, str) or not name.strip():
        raise ValueError('name is missing')
    if not isinstance(url, str) or not url.strip():
        raise ValueError('url is missing')
    url = url.strip()
    check_address(url, kind)
    name = ' '.join(name.split())
    if len(name) > 100 or len(url) > 500:
        raise ValueError('name or url is too long')
    return name, url


def check_address(url, kind):
    if kind == 'tcp':
        split_port(url)
    elif kind == 'dns':
        check_name(url)
    elif not url.lower().startswith(('http://', 'https://')):
        raise ValueError('url must start with http or https')


def clean_codes(text):
    codes = [code.strip() for code in text.split(',') if code.strip()]
    if not codes:
        return '200'
    for code in codes:
        if not code.isdigit() or not 100 <= int(code) <= 599:
            raise ValueError('status codes must be like 200, 401')
    if len(codes) > 10:
        raise ValueError('too many status codes')
    return ', '.join(codes)


def save_site(site):
    db.session.add(site)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ValueError('name is already used')


def active_sites():
    return Site.query.filter_by(paused=False).order_by(Site.name).all()


def import_sites(sites):
    names = [site['name'] for site in sites]
    for values in sites:
        site = Site.query.filter_by(name=values['name']).first()
        if site is None:
            site = Site(name=values['name'])
            db.session.add(site)
        site.url = values['url']
        site.kind = values['kind']
        site.paused = False
    paused = [site for site in active_sites() if site.name not in names]
    db.session.commit()
    for site in paused:
        pause_site(site, True)
    return [site.name for site in paused]


def save_check(site, result):
    result = dict(result)
    cert_end = result.pop('cert_end', None)
    # keep the old date when the site did not answer
    if cert_end or result['ok']:
        site.cert_end = cert_end
    last = Check(site_id=site.id, **result)
    db.session.add(last)
    db.session.commit()
    return last


def fails_in_row(site_id):
    last_ok = db.session.query(func.max(Check.id)).filter_by(
        site_id=site_id, ok=True).scalar()
    return Check.query.filter(Check.site_id == site_id,
                              Check.id > (last_ok or 0)).order_by(Check.id)


def open_outage(site_id):
    return Outage.query.filter_by(site_id=site_id, ended_at=None).first()


def outages(site_id, limit=20):
    return Outage.query.filter_by(site_id=site_id).order_by(
        Outage.id.desc()).limit(limit).all()


def save_outage(site, last):
    outage = open_outage(site.id)
    if last.ok and outage:
        outage.ended_at = last.at
    elif not last.ok and not outage:
        fails = fails_in_row(site.id)
        if fails.count() < FAILS_FOR_OUTAGE:
            return None
        outage = Outage(site_id=site.id, started_at=fails.first().at,
                        reason=last.error)
        db.session.add(outage)
    db.session.commit()
    return outage


def pause_site(site, paused):
    site.paused = paused
    if paused:
        # nobody knows how long it is down from here
        outage = open_outage(site.id)
        if outage:
            outage.ended_at = utc_now()
            # it is not really back, so no alert for that
            for alert in SentAlert.query.filter_by(outage_id=outage.id):
                db.session.add(SentAlert(outage_id=outage.id, kind='up',
                                         channel=alert.channel))
    db.session.commit()


def alerts_to_send(site_id, channel):
    result = []
    for outage in reversed(outages(site_id, limit=5)):
        sent = [a.kind for a in SentAlert.query.filter_by(
            outage_id=outage.id, channel=channel)]
        if outage.ended_at is None and 'down' not in sent:
            result.append((outage, 'down'))
        elif outage.ended_at and 'down' in sent and 'up' not in sent:
            result.append((outage, 'up'))
    return result


def save_sent(outage, channel, kind):
    db.session.add(SentAlert(outage_id=outage.id, channel=channel, kind=kind))
    db.session.commit()


def plan_maintenance(site_id, start, hours):
    # start is local time, empty means now
    starts_at = utc_now()
    if start:
        try:
            starts_at = to_utc(datetime.strptime(start.replace('T', ' ')[:16],
                                                 '%Y-%m-%d %H:%M'))
        except (ValueError, OverflowError):
            raise ValueError('start must be like 2017-05-16 22:00')
    ends_at = starts_at + timedelta(hours=hours)
    if ends_at <= utc_now():
        raise ValueError('this time is already over')
    db.session.add(Maintenance(site_id=site_id, starts_at=starts_at,
                               ends_at=ends_at))
    db.session.commit()


def next_maintenance(site_id):
    return Maintenance.query.filter(
        Maintenance.site_id == site_id, Maintenance.ends_at > utc_now()
    ).order_by(Maintenance.starts_at).all()


def last_checks(count):
    for site in Site.query.order_by(Site.name).all():
        yield site, history(site.id, limit=count)


def current_status():
    last = db.session.query(func.max(Check.id)).filter(
        Check.site_id == Site.id).correlate(Site).as_scalar()
    return db.session.query(Site, Check).outerjoin(
        Check, Check.id == last).order_by(Site.name).all()


def public_states():
    return [(site.name, site.state(last))
            for site, last in current_status() if site.public]


def worst_state(states):
    states = set(states)
    for state in ('down', 'unknown', 'maintenance', 'up'):
        if state in states:
            return state
    # no sites, or all are paused
    return 'paused'


def history(site_id, before=None, limit=100):
    query = Check.query.filter_by(site_id=site_id)
    if before:
        query = query.filter(Check.id < before)
    return query.order_by(Check.id.desc()).limit(limit).all()


def percent(ok, total):
    if not total:
        return None
    # cut, not round, so 99.999 is not shown as 100
    return ok * 10000 // total / 100.0


# without cast sqlalchemy gives True and not a number
ok_count = func.sum(cast(Check.ok, Integer))


def uptime(site_id, days):
    ok, total = db.session.query(ok_count, func.count()).filter(
        Check.site_id == site_id,
        Check.at >= utc_now() - timedelta(days=days)).one()
    return percent(ok, total)


def uptime_by_day(site_id, days, today=None):
    today = today or datetime.now().date()
    start = today - timedelta(days=days - 1)
    day = func.date(Check.at, 'localtime')
    rows = db.session.query(day, ok_count, func.count()).filter(
        Check.site_id == site_id, day >= str(start)).group_by(day).all()
    if not rows:
        return []
    values = dict((r[0], percent(r[1], r[2])) for r in rows)
    first = min(values)
    result = []
    while str(today) >= first:
        result.append((str(today), values.get(str(today))))
        today -= timedelta(days=1)
    return result


# name: days, minutes in one step, label
CHART_RANGES = {
    'day': (1, 15, '%H:%M'),
    'week': (7, 120, '%a %H:%M'),
    'month': (30, 360, '%d %b'),
}


def chart(site, name='day', now=None):
    days, minutes, label = CHART_RANGES[name]
    # two checks in every step, or the line has false gaps
    step = max(minutes, 2 * site.interval) * 60
    end = calendar.timegm((now or utc_now()).timetuple()) // step
    start = end - days * 24 * 3600 // step + 1
    slot = cast(func.strftime('%s', Check.at), Integer) / step
    rows = db.session.query(
        slot, func.avg(Check.ms), func.count() - ok_count).filter(
        Check.site_id == site.id,
        Check.at >= datetime.utcfromtimestamp(start * step)).group_by(slot)
    values = dict((r[0], r) for r in rows)
    data = {'labels': [], 'ms': [], 'failed': []}
    for n in range(start, end + 1):
        _, ms, failed = values.get(n, (n, None, 0))
        data['labels'].append(
            datetime.fromtimestamp(n * step).strftime(label))
        data['ms'].append(None if ms is None else int(round(ms)))
        data['failed'].append(failed)
    return data
