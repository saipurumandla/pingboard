import os
import shutil
import tempfile

from nose.tools import eq_, assert_raises

from pingboard import config


class TestConfig(object):

    def setup(self):
        self.folder = tempfile.mkdtemp()

    def teardown(self):
        shutil.rmtree(self.folder)

    def path(self, name, text=None):
        path = os.path.join(self.folder, name)
        if text is not None:
            with open(path, 'w') as f:
                f.write(text)
        return path

    def test_load_config(self):
        path = self.path('a.yaml', 'mail: {from: x@b.c, to: y@b.c}')
        eq_(config.load_config(path)['mail']['to'], ['y@b.c'])
        eq_(config.load_config(self.path('b.yaml', '')), {})

    def test_bad_config(self):
        for text in ('mail: [', 'mail: {to: a}', '- a',
                     'mail: {from: a, to: b, user: c}', 'slack: x',
                     'slack: {webhook: }', 'slack: {webhook: abc}'):
            path = self.path('a.yaml', text)
            assert_raises(config.ConfigError, config.load_config, path)

    def test_load_sites(self):
        path = self.path('a.yaml', 'sites: [{name: " a  b", url: "http://a/"}]')
        eq_(config.load_sites(path), [{'name': 'a b', 'url': 'http://a/'}])

    def test_bad_sites(self):
        for text in ('', 'sites: []', 'sites: [a]', 'sites: [{name: a}]',
                     'sites: [{name: a, url: "file:///etc/passwd"}]',
                     'sites: [{name: a, url: "http://a"},'
                     ' {name: a, url: "http://b"}]'):
            path = self.path('a.yaml', text)
            assert_raises(config.ConfigError, config.load_sites, path)

    def test_missing_config(self):
        assert_raises(config.ConfigError, config.load_config,
                      self.path('none.yaml'))
