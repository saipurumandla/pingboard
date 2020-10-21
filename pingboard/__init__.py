import os
import sys

from flask import Flask
from flask_migrate import Migrate

from pingboard import api, auth, cli, runner, scheduler
from pingboard.config import ConfigError, load_config
from pingboard.headers import add_headers
from pingboard.models import db
from pingboard.views import admin, notes, public

PACKAGE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.dirname(PACKAGE)


def create_app(db_path=None, config_path=None):
    app = Flask(__name__)
    app.config['CONFIG'] = config_path or os.environ.get(
        'PINGBOARD_CONFIG', os.path.join(HOME, 'config.yaml'))
    app.config['DB'] = db_path or os.environ.get(
        'PINGBOARD_DB', os.path.join(HOME, 'pingboard.db'))
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + app.config['DB']
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    db.init_app(app)
    Migrate(app, db, directory=os.path.join(PACKAGE, 'migrations'),
            render_as_batch=True)
    app.after_request(add_headers)
    for module in (admin, notes, public, api, cli):
        app.register_blueprint(module.bp)
    return app


def start():
    app = create_app()
    with app.app_context():
        runner.setup_log()
    try:
        conf = load_config(app.config['CONFIG'])
        auth.setup(app, conf)
    except ConfigError as e:
        print(f'pingboard: {e}', file=sys.stderr)
        # with this code gunicorn stops and does not try again and again
        sys.exit(4)
    scheduler.start(app, conf)
    return app
