from flask import current_app, redirect, request, session, url_for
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


def need_login():
    if not session.get('admin') and request.endpoint not in OPEN_PAGES:
        return redirect(url_for('login'))


def login(password):
    if not safe_str_cmp(password, current_app.config['ADMIN_PASSWORD']):
        return False
    session.clear()
    session['admin'] = True
    return True


def logout():
    session.clear()
