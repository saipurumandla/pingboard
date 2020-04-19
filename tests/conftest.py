import pytest

from pingboard import auth, create_app
from pingboard.models import db

PASSWORD = 'sésame-2015'
CONF = {'secret_key': 'x' * 32,
        'admin_password_hash': auth.generate_password_hash(PASSWORD)}


@pytest.fixture
def app(tmpdir):
    app = create_app(str(tmpdir.join('test.db')),
                     str(tmpdir.join('config.yaml')))
    auth.setup(app, CONF)
    yield app
    app.logger.handlers = []


@pytest.fixture
def database(app):
    with app.app_context():
        db.create_all()
        yield db
        db.session.remove()
        db.drop_all()
