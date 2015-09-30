#!/usr/bin/env python
import logging
import os
import sys

from flask import (Flask, abort, g, redirect, render_template, request,
                   url_for)

import auth
import store
from pingboard import ConfigError, load_config

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE_SIZE = 100

app = Flask(__name__)
app.config['DB'] = os.environ.get('PINGBOARD_DB',
                                  os.path.join(HERE, 'pingboard.db'))

app.config['CONFIG'] = os.environ.get('PINGBOARD_CONFIG',
                                      os.path.join(HERE, 'config.yaml'))


def get_db():
    if not hasattr(g, 'db'):
        g.db = store.connect(app.config['DB'])
    return g.db


@app.teardown_appcontext
def close_db(error):
    if hasattr(g, 'db'):
        g.db.close()


@app.template_filter('local')
def local_time(at):
    return store.to_local(at).strftime('%Y-%m-%d %H:%M')


@app.template_filter('percent')
def show_percent(value):
    return '-' if value is None else '%.2f%%' % value


@app.route('/')
def index():
    return render_template('index.html', sites=store.current_status(get_db()))


def get_site(site_id):
    row = store.get_site(get_db(), site_id)
    if row is None:
        abort(404)
    return row


@app.route('/site/<int:site_id>')
def site(site_id):
    db = get_db()
    row = get_site(site_id)
    before = request.args.get('before', type=int)
    checks = store.history(db, site_id, before, PAGE_SIZE + 1)
    older = None
    if len(checks) > PAGE_SIZE:
        checks = checks[:PAGE_SIZE]
        older = checks[-1]['id']
    return render_template('site.html', site=row, checks=checks, older=older,
                           day=store.uptime(db, site_id, 1),
                           week=store.uptime(db, site_id, 7),
                           month=store.uptime(db, site_id, 30),
                           days=store.uptime_by_day(db, site_id, 30))


@app.route('/add', methods=['GET', 'POST'])
def add():
    name = request.form.get('name', '')
    url = request.form.get('url', '')
    error = None
    if request.method == 'POST':
        try:
            site_id = store.add_site(get_db(), *store.clean_site(name, url))
            return redirect(url_for('site', site_id=site_id))
        except ValueError as e:
            error = e
    return render_template('form.html', title='Add site', name=name, url=url,
                           error=error)


@app.route('/site/<int:site_id>/edit', methods=['GET', 'POST'])
def edit(site_id):
    row = get_site(site_id)
    name = request.form.get('name', row['name'])
    url = request.form.get('url', row['url'])
    error = None
    if request.method == 'POST':
        try:
            store.edit_site(get_db(), site_id, *store.clean_site(name, url))
            return redirect(url_for('site', site_id=site_id))
        except ValueError as e:
            error = e
    return render_template('form.html', title='Edit site', name=name, url=url,
                           error=error)


@app.route('/site/<int:site_id>/pause', methods=['POST'])
def pause(site_id):
    get_site(site_id)
    store.set_paused(get_db(), site_id, request.form.get('paused') == '1')
    return redirect(url_for('site', site_id=site_id))


@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        if auth.login(request.form.get('password', '')):
            return redirect(url_for('index'))
        app.logger.warning('wrong password from %s', request.remote_addr)
        error = 'wrong password'
    return render_template('login.html', error=error)


@app.route('/logout', methods=['POST'])
def logout():
    auth.logout()
    return redirect(url_for('login'))


def start():
    # without a handler flask hides errors when debug is off
    app.logger.addHandler(logging.StreamHandler())
    try:
        auth.setup(app, load_config(app.config['CONFIG']))
    except ConfigError as e:
        sys.exit('pingboard: %s' % e)


if __name__ == '__main__':
    start()
    app.run()
