import os

from flask import Flask, g, render_template

import store

HERE = os.path.dirname(os.path.abspath(__file__))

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


@app.route('/')
def index():
    return render_template('index.html', sites=store.current_status(get_db()))


if __name__ == '__main__':
    app.run()
