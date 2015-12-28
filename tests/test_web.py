# coding: utf-8
import os
import re
import shutil
import tempfile

from nose.tools import eq_, assert_raises

import auth
import store
import web

OK = {'ok': True, 'status_code': 200, 'ms': 12, 'error': None}
DOWN = {'ok': False, 'status_code': None, 'ms': None, 'error': 'timeout'}
CONF = {'secret_key': 'x' * 32,
        'admin_password_hash': auth.generate_password_hash(u'sésame-2015')}


def setup_module():
    auth.setup(web.app, CONF)


class TestPages(object):

    def setup(self):
        self.folder = tempfile.mkdtemp()
        web.app.config['DB'] = os.path.join(self.folder, 'test.db')
        self.db = store.connect(web.app.config['DB'])
        self.client = web.app.test_client()

    def teardown(self):
        self.db.close()
        shutil.rmtree(self.folder)

    def post(self, path, **data):
        page = self.client.get('/login').data
        data['csrf'] = re.search('name="csrf" value="(.*?)"', page).group(1)
        return self.client.post(path, data=data)

    def login(self):
        r = self.post('/login', password=u'sésame-2015')
        eq_(r.status_code, 302)

    def test_pages_need_login(self):
        store.add_site(self.db, 'shop', 'http://shop/')
        for url in ('/', '/add', '/site/1', '/site/1/edit'):
            r = self.client.get(url)
            eq_(r.status_code, 302)
            assert r.headers['Location'].endswith('/login')
        self.post('/site/1/pause', paused=1)
        eq_(store.get_site(self.db, 1)['paused'], 0)

    def test_wrong_password(self):
        r = self.post('/login', password='nope')
        assert 'wrong password' in r.data
        eq_(self.client.get('/').status_code, 302)

    def test_logout(self):
        self.login()
        eq_(self.client.get('/').status_code, 200)
        self.post('/logout')
        eq_(self.client.get('/').status_code, 302)

    def test_post_without_csrf(self):
        self.login()
        for data in ({}, {'csrf': 'x'}):
            data.update(name='shop', url='http://shop/')
            eq_(self.client.post('/add', data=data).status_code, 400)
        eq_(store.active_sites(self.db), [])

    def test_add_and_edit(self):
        self.login()
        r = self.post('/add', name=u'café', url='http://a/', public=1)
        assert r.headers['Location'].endswith('/site/1')
        self.post('/site/1/edit', name=u'café', url='http://b/')
        row = store.get_site(self.db, 1)
        eq_((row['name'], row['url'], row['public']),
            (u'café', 'http://b/', 0))

    def test_bad_site(self):
        self.login()
        store.add_site(self.db, 'shop', 'http://shop/')
        assert 'http or https' in self.post('/add', name='a', url='ftp://a').data
        assert 'already used' in self.post('/add', name='shop',
                                           url='http://a/').data

    def test_status_of_sites(self):
        self.login()
        for name, result in (('one', OK), ('two', DOWN), ('three', None)):
            site = store.add_site(self.db, name, 'http://a/')
            if result:
                store.save_check(self.db, site, result)
        text = ' '.join(re.sub('<[^>]+>', ' ', self.client.get('/').data)
                        .split())
        assert 'one up 12 ms' in text, text
        assert 'two down, timeout' in text, text
        assert 'three unknown' in text, text

    def test_name_is_escaped(self):
        self.login()
        store.add_site(self.db, '<script>x', 'http://a/')
        for url in ('/', '/site/1', '/site/1/edit'):
            assert '<script>' not in self.client.get(url).data

    def test_history_pages(self):
        self.login()
        site = store.add_site(self.db, 'shop', 'http://shop/')
        for _ in range(web.PAGE_SIZE + 1):
            store.save_check(self.db, site, OK)
        assert 'before=2' in self.client.get('/site/1').data
        assert 'before=' not in self.client.get('/site/1?before=2').data

    def test_pause(self):
        self.login()
        store.add_site(self.db, 'shop', 'http://shop/')
        self.post('/site/1/pause', paused=1)
        assert 'This site is paused' in self.client.get('/site/1').data
        self.post('/site/1/pause', paused=0)
        eq_(len(store.active_sites(self.db)), 1)

    def test_not_found(self):
        self.login()
        for url in ('/site/9', '/site/9/edit', '/nope'):
            eq_(self.client.get(url).status_code, 404)

    def test_public_page_has_no_private_data(self):
        site = store.add_site(self.db, 'shop', 'http://shop/?key=abc', True)
        store.add_site(self.db, 'hidden', 'http://hidden/')
        store.save_check(self.db, site, DOWN)
        r = self.client.get('/status')
        eq_(r.status_code, 200)
        assert 'shop' in r.data and 'down' in r.data
        for text in ('http://', 'abc', 'timeout', 'hidden'):
            assert text not in r.data, text


def test_bad_auth_config():
    for conf in ({}, dict(CONF, secret_key='short'),
                 dict(CONF, admin_password_hash='plain'),
                 dict(CONF, admin_password='x')):
        assert_raises(auth.ConfigError, auth.setup, web.app, conf)
