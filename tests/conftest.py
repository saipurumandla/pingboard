import pytest

from pingboard import app
from pingboard.models import db


@pytest.fixture
def database():
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite://'
    with app.app_context():
        db.create_all()
        yield db
        db.session.remove()
        db.drop_all()
