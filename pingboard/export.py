import csv
import io

from pingboard.api import utc_text
from pingboard.models import Check

FIELDS = ['time_utc', 'ok', 'status_code', 'ms', 'error']
STEP = 1000


def csv_lines(site_id):
    yield to_line(FIELDS)
    last_id = 0
    while True:
        # in steps, a year of checks does not fit in memory
        rows = Check.query.filter(
            Check.site_id == site_id, Check.id > last_id).order_by(
            Check.id).limit(STEP).all()
        if not rows:
            break
        last_id = rows[-1].id
        yield ''.join(to_line([utc_text(row.at), int(row.ok), row.status_code,
                               row.ms, row.error]) for row in rows)


def to_line(values):
    out = io.StringIO()
    csv.writer(out).writerow(values)
    return out.getvalue()
