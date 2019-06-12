import hashlib
import secrets
from datetime import timedelta

from pingboard.models import ApiToken, db, utc_now


def make_hash(token):
    # the token is long and random, so a fast hash is enough
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def create(name):
    name = ' '.join(name.split())
    if not name or len(name) > 100:
        raise ValueError('name must have 1 to 100 characters')
    token = secrets.token_urlsafe(32)
    db.session.add(ApiToken(name=name, token_hash=make_hash(token)))
    db.session.commit()
    return token


def find(header):
    kind, _, token = (header or '').partition(' ')
    if kind.lower() != 'bearer' or not token:
        return None
    row = ApiToken.query.filter_by(token_hash=make_hash(token.strip())).first()
    now = utc_now()
    # not on every request, it is a write
    if row and (not row.used_at or now - row.used_at > timedelta(hours=1)):
        row.used_at = now
        db.session.commit()
    return row


def all_tokens():
    return ApiToken.query.order_by(ApiToken.name, ApiToken.id).all()
