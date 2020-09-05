from collections import namedtuple
from datetime import datetime, timedelta
from urllib.parse import urlsplit

from flask_sqlalchemy import SQLAlchemy

KINDS = {'http': 'web page', 'tcp': 'port', 'dns': 'dns record'}
RECORDS = ('A', 'AAAA', 'CNAME', 'MX', 'NS', 'TXT')
# minutes
INTERVALS = (1, 5, 15, 30, 60)

db = SQLAlchemy()


def utc_now():
    return datetime.utcnow().replace(microsecond=0)


Target = namedtuple('Target', 'kind url record expect_text ok_codes')


class Site(db.Model):
    __tablename__ = 'sites'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    kind = db.Column(db.String(10), nullable=False, default='http')
    # host:port when kind is tcp, only a name when it is dns
    url = db.Column(db.String(500), nullable=False)
    record = db.Column(db.String(10), nullable=False, default='A')
    paused = db.Column(db.Boolean, nullable=False, default=False)
    public = db.Column(db.Boolean, nullable=False, default=False)
    interval = db.Column(db.Integer, nullable=False, default=5)
    expect_text = db.Column(db.String(200))
    expect_status = db.Column(db.String(50), nullable=False, default='200')
    alert_mail = db.Column(db.Boolean, nullable=False, default=True)
    alert_slack = db.Column(db.Boolean, nullable=False, default=True)
    cert_end = db.Column(db.DateTime)

    def state(self, last, now=None):
        if self.paused:
            return 'paused'
        # checks can be stopped, old result says nothing about now
        too_old = timedelta(minutes=2 * self.interval + 10)
        if last is None or (now or utc_now()) - last.at > too_old:
            return 'unknown'
        if not last.ok and self.in_maintenance(now):
            return 'maintenance'
        return 'up' if last.ok else 'down'

    def in_maintenance(self, now=None):
        now = now or utc_now()
        return Maintenance.query.filter(
            Maintenance.site_id == self.id, Maintenance.starts_at <= now,
            Maintenance.ends_at > now).count() > 0

    def host(self):
        # an url without scheme needs the slashes
        url = self.url if self.kind == 'http' else '//' + self.url
        try:
            return urlsplit(url).hostname
        except ValueError:
            return None

    def target(self):
        codes = [int(code) for code in self.expect_status.split(',')]
        return Target(self.kind, self.url, self.record, self.expect_text,
                      codes)


class Check(db.Model):
    __tablename__ = 'checks'
    # first one is for the last check, second for a time range
    __table_args__ = (db.Index('checks_site', 'site_id'),
                      db.Index('checks_site_at', 'site_id', 'at'))

    id = db.Column(db.Integer, primary_key=True)
    site_id = db.Column(db.Integer, db.ForeignKey('sites.id'), nullable=False)
    # always utc
    at = db.Column(db.DateTime, nullable=False, default=utc_now)
    ok = db.Column(db.Boolean, nullable=False)
    status_code = db.Column(db.Integer)
    ms = db.Column(db.Integer)
    error = db.Column(db.Text)


class Outage(db.Model):
    __tablename__ = 'outages'
    __table_args__ = (db.Index('outages_site', 'site_id'),)

    id = db.Column(db.Integer, primary_key=True)
    site_id = db.Column(db.Integer, db.ForeignKey('sites.id'), nullable=False)
    started_at = db.Column(db.DateTime, nullable=False)
    # empty when it is still down
    ended_at = db.Column(db.DateTime)
    reason = db.Column(db.Text)

    def length(self, now=None):
        seconds = ((self.ended_at or now or utc_now()) -
                   self.started_at).total_seconds()
        minutes = int(seconds // 60)
        if minutes < 60:
            return f'{minutes} min'
        if minutes < 24 * 60:
            return '%d h %d min' % divmod(minutes, 60)
        return '%d d %d h' % divmod(minutes // 60, 24)


class SentAlert(db.Model):
    __tablename__ = 'sent_alerts'
    __table_args__ = (db.UniqueConstraint('outage_id', 'channel', 'kind'),)

    id = db.Column(db.Integer, primary_key=True)
    outage_id = db.Column(db.Integer, db.ForeignKey('outages.id'),
                          nullable=False)
    channel = db.Column(db.String(20), nullable=False)
    # down or up
    kind = db.Column(db.String(10), nullable=False)
    sent_at = db.Column(db.DateTime, nullable=False, default=utc_now)


class CertWarning(db.Model):
    __tablename__ = 'cert_warnings'

    id = db.Column(db.Integer, primary_key=True)
    site_id = db.Column(db.Integer, db.ForeignKey('sites.id'), nullable=False)
    channel = db.Column(db.String(20), nullable=False)
    cert_end = db.Column(db.DateTime, nullable=False)


class Maintenance(db.Model):
    __tablename__ = 'maintenance'
    __table_args__ = (db.Index('maintenance_site', 'site_id'),)

    id = db.Column(db.Integer, primary_key=True)
    site_id = db.Column(db.Integer, db.ForeignKey('sites.id'), nullable=False)
    starts_at = db.Column(db.DateTime, nullable=False)
    ends_at = db.Column(db.DateTime, nullable=False)


class DailyTotal(db.Model):
    __tablename__ = 'daily_totals'

    site_id = db.Column(db.Integer, db.ForeignKey('sites.id'),
                        primary_key=True)
    # local day of the server, like on the site page
    day = db.Column(db.Date, primary_key=True)
    checks = db.Column(db.Integer, nullable=False)
    failed = db.Column(db.Integer, nullable=False)
    avg_ms = db.Column(db.Integer)


class ApiToken(db.Model):
    __tablename__ = 'api_tokens'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    token_hash = db.Column(db.String(64), nullable=False, unique=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    used_at = db.Column(db.DateTime)


class Incident(db.Model):
    __tablename__ = 'incidents'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    solved_at = db.Column(db.DateTime)
    notes = db.relationship('IncidentNote', order_by='IncidentNote.id.desc()',
                            cascade='all, delete-orphan')


class IncidentNote(db.Model):
    __tablename__ = 'incident_notes'

    id = db.Column(db.Integer, primary_key=True)
    incident_id = db.Column(db.Integer, db.ForeignKey('incidents.id'),
                            nullable=False)
    at = db.Column(db.DateTime, nullable=False, default=utc_now)
    text = db.Column(db.Text, nullable=False)
