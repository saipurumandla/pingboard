from flask import (Blueprint, Response, abort, redirect, render_template,
                   request, stream_with_context, url_for)
from werkzeug.exceptions import NotFound

from pingboard import auth, certs, store, tokens, totals
from pingboard.export import csv_lines
from pingboard.models import (INTERVALS, KINDS, RECORDS, ApiToken, Maintenance,
                              Site, db, utc_now)

PAGE_SIZE = 100
MAINTENANCE_HOURS = (1, 2, 4, 8, 24)

bp = Blueprint('admin', __name__)
bp.before_request(auth.need_login)


@bp.app_template_filter('local')
def local_time(at):
    return store.to_local(at).strftime('%Y-%m-%d %H:%M')


@bp.app_template_filter('percent')
def show_percent(value):
    return '-' if value is None else '%.2f%%' % value


@bp.app_errorhandler(OverflowError)
def number_too_big(error):
    # sqlite can not take it, so there is no such site
    return NotFound().get_response()


@bp.route('/')
def index():
    return render_template('index.html', sites=store.current_status())


@bp.route('/site/<int:site_id>')
def site(site_id):
    row = Site.query.get_or_404(site_id)
    before = request.args.get('before', type=int)
    checks = store.history(site_id, before, PAGE_SIZE + 1)
    older = None
    if len(checks) > PAGE_SIZE:
        checks = checks[:PAGE_SIZE]
        older = checks[-1].id
    chart_range = request.args.get('range')
    if chart_range not in store.CHART_RANGES:
        chart_range = 'day'
    cert_days = row.cert_end and certs.days_left(row.cert_end)
    return render_template('site.html', site=row, checks=checks, older=older,
                           kinds=KINDS,
                           cert_days=cert_days, warn_days=certs.WARN_DAYS,
                           chart=store.chart(row, chart_range),
                           chart_range=chart_range,
                           outages=store.outages(site_id),
                           day=store.uptime(site_id, 1),
                           week=store.uptime(site_id, 7),
                           month=store.uptime(site_id, 30),
                           year=totals.uptime_year(site_id),
                           days=store.uptime_by_day(site_id, 30))


@bp.route('/add', methods=['GET', 'POST'])
def add():
    return save_form('Add site', Site(name='', url=''))


@bp.route('/site/<int:site_id>/edit', methods=['GET', 'POST'])
def edit(site_id):
    return save_form('Edit site', Site.query.get_or_404(site_id))


def save_form(title, row):
    error = None
    form = {'name': row.name, 'url': row.url, 'public': row.public,
            'kind': row.kind or 'http', 'record': row.record or 'A',
            'interval': row.interval or 5,
            'expect_text': row.expect_text or '',
            'expect_status': row.expect_status or '200',
            # new site has None here until it is saved
            'alert_mail': row.alert_mail is not False,
            'alert_slack': row.alert_slack is not False}
    if request.method == 'POST':
        form = {'name': request.form.get('name', ''),
                'url': request.form.get('url', ''),
                'kind': request.form.get('kind', 'http'),
                'record': request.form.get('record', 'A'),
                'public': 'public' in request.form,
                'interval': request.form.get('interval', type=int),
                'expect_text': request.form.get('expect_text', '').strip(),
                'expect_status': request.form.get('expect_status', ''),
                'alert_mail': 'alert_mail' in request.form,
                'alert_slack': 'alert_slack' in request.form}
        try:
            row.name, row.url = store.clean_site(form['name'], form['url'],
                                                 form['kind'])
            row.kind = form['kind']
            if form['interval'] not in INTERVALS:
                raise ValueError('choose an interval from the list')
            if form['record'] not in RECORDS:
                raise ValueError('choose a dns record from the list')
            row.record = form['record']
            row.expect_status = store.clean_codes(form['expect_status'])
            row.public = form['public']
            row.interval = form['interval']
            row.alert_mail = form['alert_mail']
            row.alert_slack = form['alert_slack']
            row.expect_text = form['expect_text'][:200] or None
            store.save_site(row)
            return redirect(url_for('.site', site_id=row.id))
        except ValueError as e:
            error = e
    return render_template('form.html', title=title, site=form, error=error,
                           intervals=INTERVALS, kinds=KINDS, records=RECORDS)


@bp.route('/site/<int:site_id>/checks.csv')
def export(site_id):
    Site.query.get_or_404(site_id)
    name = f'pingboard-{site_id}.csv'
    return Response(
        stream_with_context(csv_lines(site_id)), mimetype='text/csv',
        headers={'Content-Disposition': f'attachment; filename={name}'})


@bp.route('/site/<int:site_id>/pause', methods=['POST'])
def pause(site_id):
    row = Site.query.get_or_404(site_id)
    store.pause_site(row, request.form.get('paused') == '1')
    return redirect(url_for('.site', site_id=site_id))


@bp.route('/site/<int:site_id>/maintenance', methods=['GET', 'POST'])
def maintenance(site_id):
    row = Site.query.get_or_404(site_id)
    error = None
    if request.method == 'POST':
        hours = request.form.get('hours', type=int)
        if hours not in MAINTENANCE_HOURS:
            abort(400)
        try:
            store.plan_maintenance(site_id, request.form.get('start', ''),
                                   hours)
            return redirect(url_for('.maintenance', site_id=site_id))
        except ValueError as e:
            error = e
    return render_template('maintenance.html', site=row, error=error,
                           hours=MAINTENANCE_HOURS,
                           plans=store.next_maintenance(site_id),
                           now=utc_now(), start=request.form.get('start', ''))


@bp.route('/maintenance/<int:plan_id>/end', methods=['POST'])
def end_maintenance(plan_id):
    plan = Maintenance.query.get_or_404(plan_id)
    site_id = plan.site_id
    db.session.delete(plan)
    db.session.commit()
    return redirect(url_for('.maintenance', site_id=site_id))


@bp.route('/tokens', methods=['GET', 'POST'])
def api_tokens():
    token = error = None
    if request.method == 'POST':
        try:
            token = tokens.create(request.form.get('name', ''))
        except ValueError as e:
            error = e
    return render_template('tokens.html', tokens=tokens.all_tokens(),
                           token=token, error=error)


@bp.route('/tokens/<int:token_id>/delete', methods=['POST'])
def delete_token(token_id):
    db.session.delete(ApiToken.query.get_or_404(token_id))
    db.session.commit()
    return redirect(url_for('.api_tokens'))


@bp.route('/logout', methods=['POST'])
def logout():
    auth.logout()
    return redirect(url_for('public.login'))
