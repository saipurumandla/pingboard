from flask import Blueprint, jsonify

from pingboard import store
from pingboard.models import utc_now

bp = Blueprint('api', __name__, url_prefix='/api')


def utc_text(at):
    return at and at.strftime('%Y-%m-%dT%H:%M:%SZ')


@bp.route('/status')
def status():
    # same data as the public page, not more
    sites = store.public_states()
    return jsonify(state=store.worst_state(state for _, state in sites),
                   time=utc_text(utc_now()),
                   sites=[{'name': name, 'state': state}
                          for name, state in sites])
