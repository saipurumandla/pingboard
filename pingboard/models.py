from datetime import datetime, timedelta

from flask_sqlalchemy import SQLAlchemy

OLD_AFTER = timedelta(hours=1)

db = SQLAlchemy()


def utc_now():
    return datetime.utcnow().replace(microsecond=0)


class Site(db.Model):
    __tablename__ = 'sites'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    url = db.Column(db.String(500), nullable=False)
    alerted = db.Column(db.Boolean, nullable=False, default=False)
    paused = db.Column(db.Boolean, nullable=False, default=False)
    public = db.Column(db.Boolean, nullable=False, default=False)

    def state(self, last, now=None):
        if self.paused:
            return 'paused'
        # checks can be stopped, old result says nothing about now
        if last is None or (now or utc_now()) - last.at > OLD_AFTER:
            return 'unknown'
        return 'up' if last.ok else 'down'


class Check(db.Model):
    __tablename__ = 'checks'

    id = db.Column(db.Integer, primary_key=True)
    site_id = db.Column(db.Integer, db.ForeignKey('sites.id'), nullable=False)
    # always utc
    at = db.Column(db.DateTime, nullable=False, default=utc_now)
    ok = db.Column(db.Boolean, nullable=False)
    status_code = db.Column(db.Integer)
    ms = db.Column(db.Integer)
    error = db.Column(db.Text)
