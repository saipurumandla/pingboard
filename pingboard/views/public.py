import time

from flask import (Blueprint, current_app, redirect, render_template, request,
                   url_for)

from pingboard import auth, store

bp = Blueprint('public', __name__)


@bp.route('/status')
def status():
    sites = [(site.name, site.state(last))
             for site, last in store.current_status() if site.public]
    return render_template('status.html', sites=sites,
                           states=[state for name, state in sites],
                           now=time.strftime('%Y-%m-%d %H:%M %Z'))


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
