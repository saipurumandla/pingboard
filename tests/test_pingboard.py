import os
import shutil
import socket
import tempfile

import mock
from nose.tools import eq_, assert_raises

import pingboard
import store

OK = {'ok': True, 'status_code': 200, 'ms': 12, 'error': None}
DOWN = {'ok': False, 'status_code': None, 'ms': None, 'error': 'timeout'}


class TestAlerts(object):

    def setup(self):
        self.db = store.connect(':memory:')
        store.add_site(self.db, 'a', 'http://a/')
        self.conf = {'mail': {'from': 'x@example.com',
                              'to': ['y@example.com']}}

    def run(self, *results):
        sent = []
        with mock.patch('pingboard.check', side_effect=results):
            with mock.patch('pingboard.alerts') as alerts:
                alerts.site_down.side_effect = lambda *a: sent.append('down')
                alerts.site_up.side_effect = lambda *a: sent.append('up')
                for _ in results:
                    pingboard.run(self.db, self.conf)
        return sent

    def test_one_failure_is_silent(self):
        eq_(self.run(OK, DOWN, OK), [])

    def test_one_alert_for_one_outage(self):
        eq_(self.run(DOWN, DOWN, DOWN, DOWN, OK, OK), ['down', 'up'])

    def test_new_outage_new_alert(self):
        eq_(self.run(DOWN, DOWN, OK, DOWN, DOWN),
            ['down', 'up', 'down'])

    def test_mail_server_down(self):
        with mock.patch('pingboard.check', return_value=DOWN):
            with mock.patch('pingboard.alerts.site_down',
                            side_effect=socket.error('refused')):
                pingboard.run(self.db, self.conf)
                pingboard.run(self.db, self.conf)
        count, = self.db.execute('select count(*) from checks').fetchone()
        eq_(count, 2)
        eq_(self.run(DOWN), ['down'])

    def test_no_mail_config(self):
        del self.conf['mail']
        eq_(self.run(DOWN, DOWN), [])

    def test_paused_site_is_not_checked(self):
        store.set_paused(self.db, 1, True)
        with mock.patch('pingboard.check') as check:
            pingboard.run(self.db, self.conf)
        eq_(check.called, False)


class TestFiles(object):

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
        eq_(pingboard.load_config(path)['mail']['to'], ['y@b.c'])
        eq_(pingboard.load_config(self.path('b.yaml', '')), {})

    def test_bad_config(self):
        for text in ('mail: [', 'mail: {to: a}', '- a',
                     'mail: {from: a, to: b, user: c}'):
            path = self.path('a.yaml', text)
            assert_raises(pingboard.ConfigError, pingboard.load_config, path)

    def test_load_sites(self):
        path = self.path('a.yaml', 'sites: [{name: " a  b", url: "http://a/"}]')
        eq_(pingboard.load_sites(path), [{'name': 'a b', 'url': 'http://a/'}])

    def test_bad_sites(self):
        for text in ('', 'sites: []', 'sites: [a]', 'sites: [{name: a}]',
                     'sites: [{name: a, url: "file:///etc/passwd"}]',
                     'sites: [{name: a, url: "http://a"},'
                     ' {name: a, url: "http://b"}]'):
            path = self.path('a.yaml', text)
            assert_raises(pingboard.ConfigError, pingboard.load_sites, path)

    def test_missing_config(self):
        assert_raises(pingboard.ConfigError, pingboard.load_config,
                      self.path('none.yaml'))

    def test_second_run_does_not_get_lock(self):
        path = self.path('x.lock')
        first = pingboard.lock(path)
        assert first is not None
        eq_(pingboard.lock(path), None)
        first.close()
        assert pingboard.lock(path) is not None

    def test_error_is_in_log(self):
        path = self.path('a.log')
        code = self.main('-c', self.path('none.yaml'), '-l', path,
                         '-d', self.path('a.db'))
        eq_(code, 2)
        with open(path) as f:
            text = f.read()
        assert 'ERROR cannot read' in text, text

    def main(self, *args):
        with mock.patch('sys.argv', ['pingboard.py'] + list(args)):
            try:
                return pingboard.main()
            finally:
                pingboard.log.handlers = []
