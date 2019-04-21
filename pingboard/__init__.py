import os
import sys

from flask import Flask
from flask_migrate import Migrate

from pingboard.config import ConfigError, load_config
from pingboard.models import db

PACKAGE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.dirname(PACKAGE)

app = Flask(__name__)
app.config['CONFIG'] = os.environ.get('PINGBOARD_CONFIG',
                                      os.path.join(HOME, 'config.yaml'))
app.config['DB'] = os.environ.get('PINGBOARD_DB',
                                  os.path.join(HOME, 'pingboard.db'))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + app.config['DB']
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['LOGGER_HANDLER_POLICY'] = 'never'
db.init_app(app)
Migrate(app, db, directory=os.path.join(PACKAGE, 'migrations'),
        render_as_batch=True)

# these need app, so they come last
from pingboard import api, auth, cli, runner, scheduler  # noqa
from pingboard.views import admin, public  # noqa

app.register_blueprint(admin.bp)
app.register_blueprint(public.bp)
app.register_blueprint(api.bp)


def start():
    with app.app_context():
        runner.setup_log()
    try:
        conf = load_config(app.config['CONFIG'])
        auth.setup(app, conf)
    except ConfigError as e:
        sys.exit('pingboard: %s' % e)
    scheduler.start(app, conf)
    return app
