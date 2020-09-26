import time

from flask import (Blueprint, Response, current_app, jsonify, redirect,
                   render_template, request, url_for)
from sqlalchemy.exc import SQLAlchemyError

from pingboard import auth, incidents, scheduler, store
from pingboard.models import Site, db

bp = Blueprint('public', __name__)


@bp.route('/status')
def status():
    sites = store.public_states()
    return render_template('status.html', sites=sites,
                           open=incidents.open_incidents(),
                           solved=incidents.solved_incidents(
                               incidents.SHOW_SOLVED),
                           state=store.worst_state(s for _, s in sites),
                           now=time.strftime('%Y-%m-%d %H:%M %Z'))


@bp.route('/badge/<int:site_id>.svg')
def badge(site_id):
    Site.query.filter_by(id=site_id, public=True).first_or_404()
    value = store.uptime(site_id, 30)
    text = 'no data' if value is None else f'{value:.2f}%'
    color = '#666'
    if value is not None:
        color = '#2d7d38' if value >= 99 else '#b3261e'
    image = render_template('badge.svg', text=text, color=color,
                            width=10 + 7 * len(text))
    return Response(image, mimetype='image/svg+xml',
                    headers={'Cache-Control': 'public, max-age=300'})


@bp.route('/health')
def health():
    try:
        db.session.execute('select count(*) from sites')
        database = True
    except SQLAlchemyError:
        current_app.logger.exception('health: no database')
        database = False
    checks = scheduler.is_running(current_app)
    ok = database and checks
    return jsonify(ok=ok, database=database, checks=checks), 200 if ok else 503


@bp.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        if auth.login(request.form.get('password', '')):
            return redirect(url_for('admin.index'))
        current_app.logger.warning('wrong password from %s',
                                   request.remote_addr)
        error = 'wrong password'
    return render_template('login.html', error=error)
