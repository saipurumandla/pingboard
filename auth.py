import os

from flask import abort, current_app, redirect, request, session, url_for
from werkzeug.security import safe_str_cmp

from pingboard import ConfigError

OPEN_PAGES = ('login', 'static')


def setup(app, conf):
    password = conf.get('admin_password')
    secret = conf.get('secret_key')
    if not isinstance(password, basestring) or len(password) < 8:
        raise ConfigError('admin_password needs 8 or more characters, in quotes')
    if not isinstance(secret, basestring) or len(secret) < 20:
        raise ConfigError('secret_key needs 20 or more characters, in quotes')
    app.secret_key = secret
    app.config['ADMIN_PASSWORD'] = password
    app.before_request(need_login)
    app.before_request(check_csrf)
    app.jinja_env.globals['csrf_token'] = csrf_token


def need_login():
    if not session.get('admin') and request.endpoint not in OPEN_PAGES:
        return redirect(url_for('login'))


def csrf_token():
    if 'csrf' not in session:
        session['csrf'] = os.urandom(16).encode('hex')
    return session['csrf']


def check_csrf():
    if request.method == 'POST':
        if not safe_str_cmp(request.form.get('csrf', ''), csrf_token()):
            abort(400, 'This form is too old. Go back, reload the page and '
                       'try again.')


def login(password):
    if not safe_str_cmp(password, current_app.config['ADMIN_PASSWORD']):
        return False
    session.clear()
    session['admin'] = True
    return True


def logout():
    session.clear()
