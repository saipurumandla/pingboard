import os
from unittest import mock

import pytest
from click.testing import CliRunner
from flask.cli import ScriptInfo

from pingboard import app, cli, runner, store
from pingboard.models import Site

OK = {'ok': True, 'status_code': 200, 'ms': 12, 'error': None}
DOWN = {'ok': False, 'status_code': None, 'ms': None, 'error': 'timeout'}


class TestCli:

    @pytest.fixture(autouse=True)
    def prepare(self, database, tmpdir):
        self.folder = str(tmpdir)
        app.config['DB'] = self.path('test.db')
        app.config['CONFIG'] = self.path('config.yaml', '')
        yield
        app.logger.handlers = []

    def path(self, name, text=None):
        path = os.path.join(self.folder, name)
        if text is not None:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(text)
        return path

    def call(self, command, *args):
        info = ScriptInfo(create_app=lambda info: app)
        return CliRunner().invoke(command, args, obj=info)

    def test_check(self):
        for name in ('one', 'two'):
            store.save_site(Site(name=name, url='http://a/'))
        with mock.patch('pingboard.runner.check_site', side_effect=[OK, DOWN]):
            result = self.call(cli.check, '-q')
        assert result.exit_code == 1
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
        assert result.exit_code == 1

    def test_import_and_report(self):
        path = self.path('a.yaml', 'sites: [{name: shop, url: "http://a/"}]')
        assert self.call(cli.import_sites, path).output == '1 sites imported\n'
        store.save_check(Site.query.first(), OK)
        output = self.call(cli.report).output
        assert output.startswith('shop\n') and '12 ms' in output

    def test_unicode_names(self):
        text = 'sites: [{name: %s, url: "http://a/"}]'
        self.call(cli.import_sites, self.path('a.yaml', text % 'café'))
        with mock.patch('pingboard.runner.check_site', side_effect=[DOWN]):
            assert 'café' in self.call(cli.check).output
        assert 'café' in self.call(cli.report).output
        result = self.call(cli.import_sites, self.path('a.yaml', text % 'b'))
        assert 'not in file, paused: café' in result.output

    def test_import_bad_file(self):
        result = self.call(cli.import_sites, self.path('a.yaml', 'sites:'))
        assert result.exit_code == 1
        assert 'needs a "sites" list' in result.output

    def test_report_without_checks(self):
        store.save_site(Site(name='shop', url='http://a/'))
        assert 'no checks yet' in self.call(cli.report).output

    def test_backup(self):
        result = self.call(cli.backup, self.folder)
        assert result.exit_code == 1 and 'no database' in result.output

    def test_password(self):
        args = ('--password', 'long enough')
        assert 'pbkdf2:sha256' in self.call(cli.password, *args).output
        assert self.call(cli.password, '--password', 'short').exit_code == 1
