import getpass
import os
import sys

from flask import abort, current_app, redirect, request, session, url_for
from werkzeug.security import (check_password_hash, generate_password_hash,
                               safe_str_cmp)

from pingboard import ConfigError

OPEN_PAGES = ('login', 'static', 'status')
HASH_METHOD = 'pbkdf2:sha256:50000'


def setup(app, conf):
    password_hash = conf.get('admin_password_hash')
    secret = conf.get('secret_key')
    if 'admin_password' in conf:
        raise ConfigError('admin_password is not used any more, run '
                          '"python auth.py" and save the hash')
    if not isinstance(password_hash, basestring) or '$' not in password_hash:
        raise ConfigError('admin_password_hash is missing, make it with '
                          '"python auth.py"')
    if not isinstance(secret, basestring) or len(secret) < 20:
        raise ConfigError('secret_key needs 20 or more characters, in quotes')
    app.secret_key = secret
    app.config['SESSION_COOKIE_SECURE'] = bool(conf.get('https'))
    app.config['ADMIN_PASSWORD_HASH'] = password_hash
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
    if not check_password_hash(current_app.config['ADMIN_PASSWORD_HASH'],
                               password):
        return False
    session.clear()
    session['admin'] = True
    return True


def logout():
    session.clear()


def main():
    password = getpass.getpass('New password: ')
    if len(password) < 8:
        sys.exit('needs 8 or more characters')
    if getpass.getpass('Again: ') != password:
        sys.exit('passwords are not the same')
    print 'admin_password_hash: "%s"' % generate_password_hash(
        password.decode(sys.stdin.encoding or 'utf-8'), HASH_METHOD)


if __name__ == '__main__':
    main()
