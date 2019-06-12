from functools import wraps

from flask import Blueprint, abort, jsonify, request

from pingboard import store, tokens
from pingboard.models import Site, utc_now

bp = Blueprint('api', __name__, url_prefix='/api')
PAGE_SIZE = 100


def utc_text(at):
    return at and at.strftime('%Y-%m-%dT%H:%M:%SZ')


def need_token(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if tokens.find(request.headers.get('Authorization')) is None:
            abort(401)
        return view(*args, **kwargs)
    return wrapper


@bp.errorhandler(401)
def no_token(error):
    return (jsonify(error='token is missing or wrong'), 401,
            {'WWW-Authenticate': 'Bearer'})


@bp.errorhandler(404)
def not_found(error):
    return jsonify(error='not found'), 404


@bp.route('/status')
def status():
    # same data as the public page, not more
    sites = store.public_states()
    return jsonify(state=store.worst_state(state for _, state in sites),
                   time=utc_text(utc_now()),
                   sites=[{'name': name, 'state': state}
                          for name, state in sites])


@bp.route('/sites')
@need_token
def sites():
    return jsonify(sites=[
        {'id': site.id, 'name': site.name, 'kind': site.kind,
         'url': site.url, 'state': site.state(last),
         'last_check': check_data(last)}
        for site, last in store.current_status()])


@bp.route('/sites/<int:site_id>/checks')
@need_token
def checks(site_id):
    Site.query.get_or_404(site_id)
    before = request.args.get('before', type=int)
    return jsonify(checks=[check_data(row) for row in
                           store.history(site_id, before, PAGE_SIZE)])


def check_data(row):
    return row and {'id': row.id, 'time': utc_text(row.at), 'ok': row.ok,
                    'status_code': row.status_code, 'ms': row.ms,
                    'error': row.error}
