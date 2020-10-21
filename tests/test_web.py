import csv
import re
from datetime import timedelta
from unittest import mock

import pytest

from pingboard import auth, store, tokens
from pingboard.models import Site, utc_now
from pingboard.views.admin import PAGE_SIZE
from tests.conftest import CONF, PASSWORD

OK = {'ok': True, 'status_code': 200, 'ms': 12, 'error': None}
DOWN = {'ok': False, 'status_code': None, 'ms': None, 'error': 'timeout'}


def text(response):
    return response.get_data(as_text=True)


class TestPages:

    @pytest.fixture(autouse=True)
    def prepare(self, app, database):
        self.app = app
        self.client = self.app.test_client()

    def add(self, name, url='http://a/', **values):
        site = Site(name=name, url=url, **values)
        store.save_site(site)
        return site

    def post(self, path, **data):
        page = text(self.client.get('/login'))
        data['csrf'] = re.search('name="csrf" value="(.*?)"', page).group(1)
        return self.client.post(path, data=data)

    def page(self, path):
        return text(self.client.get(path))

    def login(self):
        r = self.post('/login', password=PASSWORD)
        assert r.status_code == 302

    def test_pages_need_login(self):
        self.add('shop')
        for url in ('/', '/add', '/site/1', '/site/1/edit'):
            r = self.client.get(url)
            assert r.status_code == 302
            assert r.headers['Location'].endswith('/login')
        self.post('/site/1/pause', paused=1)
        assert Site.query.get(1).paused is False

    def test_wrong_password(self):
        r = self.post('/login', password='nope')
        assert 'wrong password' in text(r)
        assert self.client.get('/').status_code == 302

    def test_logout(self):
        self.login()
        assert self.client.get('/').status_code == 200
        self.post('/logout')
        assert self.client.get('/').status_code == 302

    def test_post_without_csrf(self):
        self.login()
        for data in ({}, {'csrf': 'x'}):
            data.update(name='shop', url='http://shop/')
            assert self.client.post('/add', data=data).status_code == 400
        assert store.active_sites() == []

    def test_add_and_edit(self):
        self.login()
        r = self.post('/add', name='café', url='http://a/', public=1,
                      interval=15, expect_text='buy')
        assert Site.query.get(1).expect_text == 'buy'
        assert r.headers['Location'].endswith('/site/1')
        self.post('/site/1/edit', name='café', url='http://b/',
                  interval=60, alert_slack=1)
        row = Site.query.get(1)
        assert (row.name, row.url, row.public, row.interval) == (
            ('café', 'http://b/', False, 60))
        assert row.expect_text is None
        assert (row.alert_mail, row.alert_slack) == (False, True)

    def test_port(self):
        self.login()
        self.post('/add', name='mail', kind='tcp', url='m.example.com:25',
                  interval=5)
        assert Site.query.get(1).kind == 'tcp'
        assert 'href="m.example.com' not in self.page('/site/1')
        assert 'mail.example.com:25' in text(
            self.post('/add', name='b', kind='tcp', url='http://a/'))

    def test_dns(self):
        self.login()
        self.post('/add', name='name', kind='dns', url='example.com',
                  interval=5, record='MX', expect_text='10 m.example.com')
        page = self.page('/site/1')
        assert 'dns record MX' in page and '10 m.example.com' in page
        assert 'from the list' in text(
            self.post('/add', name='b', kind='dns', url='example.com',
                      interval=5, record='ANY'))

    def test_bad_site(self):
        self.login()
        self.add('shop')
        assert 'http or https' in text(self.post('/add', name='a',
                                                 url='ftp://a'))
        assert 'already used' in text(self.post('/add', name='shop',
                                                interval=5, url='http://a/'))
        assert 'an interval' in text(self.post('/add', name='a', interval=2,
                                               url='http://a/'))

    def test_status_of_sites(self):
        self.login()
        for name, result in (('one', OK), ('two', DOWN), ('three', None)):
            site = self.add(name)
            if result:
                store.save_check(site, result)
        page = ' '.join(re.sub('<[^>]+>', ' ', text(self.client.get('/')))
                        .split())
        assert 'one up 12 ms' in page, page
        assert 'two down, timeout' in page, page
        assert 'three unknown' in page, page

    def test_name_is_escaped(self):
        self.login()
        self.add('<script>x')
        for url in ('/', '/site/1', '/site/1/edit'):
            assert '<script>' not in self.page(url)

    def test_unicode_name(self):
        self.login()
        site = self.add('café', public=True, expect_text='été')
        store.save_check(site, dict(DOWN, error='café'))
        for url in ('/', '/site/1', '/site/1/edit', '/status'):
            assert 'café' in self.page(url)

    def test_csrf_token_is_random(self):
        tokens = set()
        for _ in range(2):
            page = text(self.app.test_client().get('/login'))
            tokens.add(re.search('value="([0-9a-f]{32})"', page).group(1))
        assert len(tokens) == 2

    def test_history_pages(self):
        self.login()
        site = self.add('shop')
        for _ in range(PAGE_SIZE + 1):
            store.save_check(site, OK)
        assert 'before=2' in self.page('/site/1')
        assert 'before=' not in self.page('/site/1?before=2')

    def test_chart_range(self):
        self.login()
        self.add('shop')
        for name in ('day', 'week', 'month'):
            assert '<strong>%s<' % name in self.page(
                '/site/1?range=' + name)
        assert '<strong>day<' in self.page('/site/1?range=x')

    def test_certificate_date(self):
        self.login()
        site = self.add('shop')
        assert 'Certificate' not in self.page('/site/1')
        for days, expected in ((30.5, '<p>Certificate ends'),
                               (30.5, '30 days left'),
                               (5, '<p class="down">Certificate ends'),
                               (-1, 'too late')):
            site.cert_end = utc_now() + timedelta(days=days)
            assert expected in self.page('/site/1')

    def test_pause(self):
        self.login()
        self.add('shop')
        self.post('/site/1/pause', paused=1)
        assert 'This site is paused' in self.page('/site/1')
        self.post('/site/1/pause', paused=0)
        assert len(store.active_sites()) == 1

    def test_maintenance(self):
        self.login()
        site = self.add('shop', public=True)
        store.save_check(site, DOWN)
        self.post('/site/1/maintenance', hours=2)
        assert 'In maintenance now' in self.page('/site/1')
        assert 'maintenance</td>' in self.page('/status')
        self.post('/maintenance/1/end')
        assert 'down</td>' in self.page('/status')
        assert 'already over' in text(self.post('/site/1/maintenance', hours=2,
                                                start='2001-01-01 10:00'))
        assert self.post('/site/1/maintenance', hours=9999).status_code == 400
        assert self.post('/maintenance/9/end').status_code == 404

    def test_tokens(self):
        assert self.client.get('/tokens').status_code == 302
        self.login()
        page = text(self.post('/tokens', name='my script'))
        token = re.search('<code>(.+?)</code>', page).group(1)
        assert tokens.find('Bearer ' + token).name == 'my script'
        assert 'my script' in self.page('/tokens')
        assert token not in self.page('/tokens')
        assert 'class="error"' in text(self.post('/tokens', name=' '))
        self.post('/tokens/1/delete')
        assert tokens.find('Bearer ' + token) is None

    def test_incidents(self):
        assert self.client.get('/incidents').status_code == 302
        assert self.post('/incidents/1').status_code == 302
        self.login()
        assert 'class="error"' in text(self.post('/incidents', title='x'))
        self.post('/incidents', title='<b>mail', text='looking')
        page = self.page('/status')
        assert '&lt;b&gt;mail' in page and 'looking' in page
        self.post('/incidents/1', text='new disk', solved=1)
        page = self.page('/status')
        assert page.index('Solved in') < page.index('new disk')
        self.post('/incidents/1/delete')
        assert 'new disk' not in self.page('/status')
        assert self.client.get('/incidents/1').status_code == 404

    def test_csv(self, monkeypatch):
        monkeypatch.setattr('pingboard.export.STEP', 2)
        site = self.add('shop')
        assert self.client.get('/site/1/checks.csv').status_code == 302
        self.login()
        for result in (OK, dict(DOWN, error='bad, "quoted"'), OK):
            store.save_check(site, result)
        store.save_check(self.add('other'), OK)
        r = self.client.get('/site/1/checks.csv')
        assert 'pingboard-1.csv' in r.headers['Content-Disposition']
        rows = list(csv.reader(text(r).splitlines()))
        assert [row[1:] for row in rows] == [
            ['ok', 'status_code', 'ms', 'error'], ['1', '200', '12', ''],
            ['0', '', '', 'bad, "quoted"'], ['1', '200', '12', '']]
        assert rows[1][0].endswith('Z')

    def test_not_found(self):
        self.login()
        for url in ('/site/9', '/site/9/edit', '/nope'):
            assert self.client.get(url).status_code == 404
        big = '9' * 30
        assert self.client.get('/site/' + big).status_code == 404
        self.add('shop')
        assert self.client.get('/site/1?before=' + big).status_code == 404

    def test_public_page_has_no_private_data(self):
        site = self.add('shop', 'http://shop/?key=abc', public=True)
        self.add('hidden')
        store.save_check(site, DOWN)
        r = self.client.get('/status')
        assert r.status_code == 200
        page = text(r)
        assert 'shop' in page and 'down' in page
        for word in ('http://', 'abc', 'timeout', 'hidden'):
            assert word not in page, word


def test_security_headers(app, database):
    client = app.test_client()
    for path in ('/status', '/login', '/', '/nope', '/static/style.css'):
        headers = client.get(path).headers
        assert "default-src 'none'" in headers['Content-Security-Policy'], path
        assert headers['X-Frame-Options'] == 'DENY'
        assert headers['X-Content-Type-Options'] == 'nosniff'
        assert 'Strict-Transport-Security' not in headers
    headers = app.test_client().get('/login').headers
    assert headers['Cache-Control'] == 'no-store'
    assert 'SameSite=Lax' in headers['Set-Cookie']
    auth.setup(app, dict(CONF, https=True))
    headers = app.test_client().get('/login').headers
    assert 'Strict-Transport-Security' in headers
    assert 'Secure' in headers['Set-Cookie']


def test_badge(app, database):
    client = app.test_client()
    for name, public in (('shop', True), ('hidden', False)):
        store.save_site(Site(name=name, url='http://a/', public=public))
    site = Site.query.get(1)
    for result, word, color in ((None, 'no data', '#666'),
                                (OK, '100.00%', '#2d7d38'),
                                (DOWN, '50.00%', '#b3261e')):
        if result:
            store.save_check(site, result)
        r = client.get('/badge/1.svg')
        assert r.mimetype == 'image/svg+xml'
        assert f'>{word}<' in text(r) and color in text(r)
        assert 'shop' not in text(r)
    for path in ('/badge/2.svg', '/badge/9.svg'):
        assert client.get(path).status_code == 404


def test_health(app, database):
    client = app.test_client()
    with mock.patch('pingboard.scheduler.is_running', return_value=True):
        r = client.get('/health')
        assert r.status_code == 200 and r.get_json()['ok'] is True
    r = client.get('/health')
    assert r.status_code == 503
    assert r.get_json() == {'ok': False, 'database': True, 'checks': False}
    with mock.patch('pingboard.scheduler.is_running', return_value=True):
        database.drop_all()
        r = client.get('/health')
    assert r.status_code == 503 and r.get_json()['database'] is False


def test_bad_auth_config(app):
    for conf in ({}, dict(CONF, secret_key='short'),
                 dict(CONF, admin_password_hash='plain'),
                 dict(CONF, admin_password='x')):
        pytest.raises(auth.ConfigError, auth.setup, app, conf)
