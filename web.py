import os

from flask import (Flask, abort, g, redirect, render_template, request,
                   url_for)

import store

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE_SIZE = 100

app = Flask(__name__)
app.config['DB'] = os.environ.get('PINGBOARD_DB',
                                  os.path.join(HERE, 'pingboard.db'))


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


@app.route('/site/<int:site_id>')
def site(site_id):
    db = get_db()
    row = store.get_site(db, site_id)
    if row is None:
        abort(404)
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


if __name__ == '__main__':
    app.run()
