from datetime import timedelta

from pingboard.models import Incident, IncidentNote, db, utc_now

# days a solved one stays on the public page
SHOW_SOLVED = 14


def create(title, text):
    title = ' '.join(title.split())
    if not title or len(title) > 100:
        raise ValueError('title must have 1 to 100 characters')
    incident = Incident(title=title)
    add_note(incident, text)
    return incident


def add_note(incident, text, solved=False):
    text = text.strip()
    if not text or len(text) > 2000:
        raise ValueError('text must have 1 to 2000 characters')
    incident.notes.append(IncidentNote(text=text))
    # a new note can also open it again
    incident.solved_at = utc_now() if solved else None
    db.session.add(incident)
    db.session.commit()
    # newest note first again
    db.session.expire(incident)


def open_incidents():
    return Incident.query.filter_by(solved_at=None).order_by(
        Incident.id.desc()).all()


def solved_incidents(days=None):
    query = Incident.query.filter(Incident.solved_at.isnot(None))
    if days:
        query = query.filter(
            Incident.solved_at > utc_now() - timedelta(days=days))
    return query.order_by(Incident.solved_at.desc()).limit(50).all()
