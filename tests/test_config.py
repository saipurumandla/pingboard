import os

import pytest

from pingboard import config


class TestConfig:

    @pytest.fixture(autouse=True)
    def prepare(self, tmpdir):
        self.folder = str(tmpdir)

    def path(self, name, text=None):
        path = os.path.join(self.folder, name)
        if text is not None:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(text)
        return path

    def test_load_config(self):
        path = self.path('a.yaml', 'mail: {from: x@b.c, to: y@b.c}')
        assert config.load_config(path)['mail']['to'] == ['y@b.c']
        assert config.load_config(self.path('b.yaml', '')) == {}

    def test_bad_config(self):
        for text in ('mail: [', 'keep_days: 30', 'keep_days: x',
                     'mail: {to: a}', '- a',
                     'mail: {from: a, to: b, user: c}', 'slack: x',
                     'slack: {webhook: }', 'slack: {webhook: abc}'):
            path = self.path('a.yaml', text)
            pytest.raises(config.ConfigError, config.load_config, path)

    def test_load_sites(self):
        path = self.path('a.yaml',
                         'sites: [{name: " a  b", url: "http://a/"}]')
        assert config.load_sites(path) == [
            {'name': 'a b', 'url': 'http://a/', 'kind': 'http'}]

    def test_bad_sites(self):
        for text in ('', 'sites: []', 'sites: [a]', 'sites: [{name: a}]',
                     'sites: [{name: a, url: "file:///etc/passwd"}]',
                     'sites: [{name: a, kind: x, url: "http://a"}]',
                     'sites: [{name: a, kind: tcp, url: "http://a"}]',
                     'sites: [{name: a, url: "http://a"},'
                     ' {name: a, url: "http://b"}]'):
            path = self.path('a.yaml', text)
            pytest.raises(config.ConfigError, config.load_sites, path)

    def test_missing_config(self):
        pytest.raises(config.ConfigError, config.load_config,
                      self.path('none.yaml'))
