#!/usr/bin/env python
import logging
import os
import sys
import time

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


app.jinja_env.filters['state'] = store.state


@app.route('/')
def index():
    return render_template('index.html', sites=store.current_status(get_db()))


@app.route('/status')
def status():
    sites = [(site['name'], store.state(site))
             for site in store.current_status(get_db()) if site['public']]
    return render_template('status.html', sites=sites,
                           states=[state for name, state in sites],
                           now=time.strftime('%Y-%m-%d %H:%M %Z'))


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
    site = {'name': '', 'url': '', 'public': False}
    return save_form('Add site', site, store.add_site)


@app.route('/site/<int:site_id>/edit', methods=['GET', 'POST'])
def edit(site_id):
    def save(db, *values):
        store.edit_site(db, site_id, *values)
        return site_id
    return save_form('Edit site', get_site(site_id), save)


def save_form(title, site, save):
    error = None
    if request.method == 'POST':
        site = {'name': request.form.get('name', ''),
                'url': request.form.get('url', ''),
                'public': 'public' in request.form}
        try:
            name, url = store.clean_site(site['name'], site['url'])
            site_id = save(get_db(), name, url, site['public'])
            return redirect(url_for('site', site_id=site_id))
        except ValueError as e:
            error = e
    return render_template('form.html', title=title, site=site, error=error)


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
