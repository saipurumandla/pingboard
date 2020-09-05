from flask import Blueprint, redirect, render_template, request, url_for

from pingboard import auth, incidents
from pingboard.models import Incident, db

bp = Blueprint('incidents', __name__, url_prefix='/incidents')
bp.before_request(auth.need_login)


@bp.route('', methods=['GET', 'POST'])
def index():
    error = None
    if request.method == 'POST':
        try:
            incident = incidents.create(request.form.get('title', ''),
                                        request.form.get('text', ''))
            return redirect(url_for('.show', incident_id=incident.id))
        except ValueError as e:
            error = e
    return render_template('incidents.html', error=error, form=request.form,
                           open=incidents.open_incidents(),
                           solved=incidents.solved_incidents())


@bp.route('/<int:incident_id>', methods=['GET', 'POST'])
def show(incident_id):
    incident = Incident.query.get_or_404(incident_id)
    error = None
    if request.method == 'POST':
        try:
            incidents.add_note(incident, request.form.get('text', ''),
                               'solved' in request.form)
            return redirect(url_for('.show', incident_id=incident_id))
        except ValueError as e:
            error = e
    return render_template('incident.html', incident=incident, error=error,
                           form=request.form)


@bp.route('/<int:incident_id>/delete', methods=['POST'])
def delete(incident_id):
    db.session.delete(Incident.query.get_or_404(incident_id))
    db.session.commit()
    return redirect(url_for('.index'))
