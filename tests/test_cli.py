import os
import shutil
import tempfile

import mock
from click.testing import CliRunner
from flask.cli import ScriptInfo
from nose.tools import eq_

from pingboard import app, cli, runner, store
from pingboard.models import Site
from tests.base import DbTest

OK = {'ok': True, 'status_code': 200, 'ms': 12, 'error': None}
DOWN = {'ok': False, 'status_code': None, 'ms': None, 'error': 'timeout'}


class TestCli(DbTest):

    def setup(self):
        super(TestCli, self).setup()
        self.folder = tempfile.mkdtemp()
        app.config['DB'] = self.path('test.db')
        app.config['CONFIG'] = self.path('config.yaml', '')

    def teardown(self):
        app.logger.handlers = []
        shutil.rmtree(self.folder)
        super(TestCli, self).teardown()

    def path(self, name, text=None):
        path = os.path.join(self.folder, name)
        if text is not None:
            with open(path, 'w') as f:
                f.write(text)
        return path

    def call(self, command, *args):
        info = ScriptInfo(create_app=lambda info: app)
        return CliRunner().invoke(command, args, obj=info)

    def test_check(self):
        for name in ('one', 'two'):
            store.save_site(Site(name=name, url='http://a/'))
        with mock.patch('pingboard.runner.check', side_effect=[OK, DOWN]):
            result = self.call(cli.check, '-q')
        eq_(result.exit_code, 1)
        assert 'two' in result.output and 'one' not in result.output

    def test_check_when_server_is_running(self):
        lock = runner.lock(app.config['DB'] + '.lock')
        result = self.call(cli.check)
        lock.close()
        assert 'does the checks' in result.output

    def test_check_without_config(self):
        os.remove(app.config['CONFIG'])
        result = self.call(cli.check)
        assert 'cannot read' in result.output
        eq_(result.exit_code, 1)

    def test_import_and_report(self):
        path = self.path('a.yaml', 'sites: [{name: shop, url: "http://a/"}]')
        eq_(self.call(cli.import_sites, path).output, '1 sites imported\n')
        store.save_check(Site.query.first(), OK)
        output = self.call(cli.report).output
        assert output.startswith('shop\n') and '12 ms' in output

    def test_password(self):
        args = ('--password', 'long enough')
        assert 'pbkdf2:sha256' in self.call(cli.password, *args).output
        eq_(self.call(cli.password, '--password', 'short').exit_code, 1)
