#!/usr/bin/env python
import logging
import os
import sys
import time

from flask import Flask, redirect, render_template, request, url_for
from flask_migrate import Migrate

import auth
import store
from config import ConfigError, load_config
from models import Site, db

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE_SIZE = 100

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.environ.get(
    'PINGBOARD_DB', os.path.join(HERE, 'pingboard.db'))
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['CONFIG'] = os.environ.get('PINGBOARD_CONFIG',
                                      os.path.join(HERE, 'config.yaml'))
db.init_app(app)
Migrate(app, db, render_as_batch=True)


@app.template_filter('local')
def local_time(at):
    return store.to_local(at).strftime('%Y-%m-%d %H:%M')


@app.template_filter('percent')
def show_percent(value):
    return '-' if value is None else '%.2f%%' % value


@app.route('/')
def index():
    return render_template('index.html', sites=store.current_status())


@app.route('/status')
def status():
    sites = [(site.name, site.state(last))
             for site, last in store.current_status() if site.public]
    return render_template('status.html', sites=sites,
                           states=[state for name, state in sites],
                           now=time.strftime('%Y-%m-%d %H:%M %Z'))


@app.route('/site/<int:site_id>')
def site(site_id):
    row = Site.query.get_or_404(site_id)
    before = request.args.get('before', type=int)
    checks = store.history(site_id, before, PAGE_SIZE + 1)
    older = None
    if len(checks) > PAGE_SIZE:
        checks = checks[:PAGE_SIZE]
        older = checks[-1].id
    return render_template('site.html', site=row, checks=checks, older=older,
                           day=store.uptime(site_id, 1),
                           week=store.uptime(site_id, 7),
                           month=store.uptime(site_id, 30),
                           days=store.uptime_by_day(site_id, 30))


@app.route('/add', methods=['GET', 'POST'])
def add():
    return save_form('Add site', Site(name='', url=''))


@app.route('/site/<int:site_id>/edit', methods=['GET', 'POST'])
def edit(site_id):
    return save_form('Edit site', Site.query.get_or_404(site_id))


def save_form(title, row):
    error = None
    form = {'name': row.name, 'url': row.url, 'public': row.public}
    if request.method == 'POST':
        form = {'name': request.form.get('name', ''),
                'url': request.form.get('url', ''),
                'public': 'public' in request.form}
        try:
            row.name, row.url = store.clean_site(form['name'], form['url'])
            row.public = form['public']
            store.save_site(row)
            return redirect(url_for('site', site_id=row.id))
        except ValueError as e:
            error = e
    return render_template('form.html', title=title, site=form, error=error)


@app.route('/site/<int:site_id>/pause', methods=['POST'])
def pause(site_id):
    row = Site.query.get_or_404(site_id)
    row.paused = request.form.get('paused') == '1'
    db.session.commit()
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
