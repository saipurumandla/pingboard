import binascii
import os

from flask import abort, current_app, redirect, request, session, url_for
from six import string_types
from werkzeug.security import (check_password_hash, generate_password_hash,
                               safe_str_cmp)

from pingboard.config import ConfigError

HASH_METHOD = 'pbkdf2:sha256:50000'


def setup(app, conf):
    password_hash = conf.get('admin_password_hash')
    secret = conf.get('secret_key')
    if 'admin_password' in conf:
        raise ConfigError('admin_password is not used any more, run '
                          '"flask password" and save the hash')
    if (not isinstance(password_hash, string_types) or
            '$' not in password_hash):
        raise ConfigError('admin_password_hash is missing, make it with '
                          '"flask password"')
    if not isinstance(secret, string_types) or len(secret) < 20:
        raise ConfigError('secret_key needs 20 or more characters, in quotes')
    app.secret_key = secret
    app.config['SESSION_COOKIE_SECURE'] = bool(conf.get('https'))
    app.config['ADMIN_PASSWORD_HASH'] = password_hash
    app.before_request(check_csrf)
    app.jinja_env.globals['csrf_token'] = csrf_token


def need_login():
    if not session.get('admin'):
        return redirect(url_for('public.login'))


def csrf_token():
    if 'csrf' not in session:
        session['csrf'] = binascii.hexlify(
            os.urandom(16)).decode('ascii')
    return session['csrf']


def check_csrf():
    if request.method == 'POST':
        if not safe_str_cmp(request.form.get('csrf', ''), csrf_token()):
            abort(400, 'This form is too old. Go back, reload the page and '
                       'try again.')


def login(password):
    if not check_password_hash(current_app.config['ADMIN_PASSWORD_HASH'],
                               password):
        return False
    session.clear()
    session['admin'] = True
    return True


def logout():
    session.clear()


def make_hash(password):
    return generate_password_hash(password, HASH_METHOD)
