from datetime import timedelta

import pytest

from pingboard import incidents
from pingboard.models import IncidentNote


def test_notes_and_solved(database):
    incident = incidents.create(' mail  is down ', 'looking')
    assert incidents.open_incidents() == [incident]
    assert incident.title == 'mail is down'
    incidents.add_note(incident, 'it was the disk', solved=True)
    assert [n.text for n in incident.notes] == ['it was the disk', 'looking']
    assert incidents.open_incidents() == []
    assert incidents.solved_incidents(14) == [incident]
    incident.solved_at -= timedelta(days=15)
    assert incidents.solved_incidents(14) == []
    assert incidents.solved_incidents() == [incident]
    incidents.add_note(incident, 'again')
    assert incidents.open_incidents() == [incident]

    database.session.delete(incident)
    database.session.commit()
    assert IncidentNote.query.count() == 0


def test_bad_text(database):
    for title, text in (('', 'a'), ('a', ' '), ('a' * 101, 'a'),
                        ('a', 'a' * 2001)):
        pytest.raises(ValueError, incidents.create, title, text)
    assert incidents.open_incidents() == []
