from models import db
from web import app


class DbTest(object):

    def setup(self):
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite://'
        self.context = app.app_context()
        self.context.push()
        db.create_all()

    def teardown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()
