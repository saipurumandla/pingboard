import ssl
from datetime import datetime

from pingboard.models import CertWarning, db, utc_now

WARN_DAYS = 14


def end_date(cert):
    if not cert or 'notAfter' not in cert:
        return None
    return datetime.utcfromtimestamp(
        ssl.cert_time_to_seconds(cert['notAfter']))


def days_left(end, now=None):
    return (end - (now or utc_now())).days


def need_warning(site, channel, now=None):
    if site.cert_end is None or days_left(site.cert_end, now) >= WARN_DAYS:
        return False
    # a new certificate has a new date, so it gets its own warning
    return CertWarning.query.filter_by(
        site_id=site.id, channel=channel,
        cert_end=site.cert_end).count() == 0


def save_warning(site, channel):
    db.session.add(CertWarning(site_id=site.id, channel=channel,
                               cert_end=site.cert_end))
    db.session.commit()
