import atexit
import os
import time
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler

from pingboard import runner, totals

# seconds, one very slow site needs about one minute
MAX_SILENCE = 300


def start(app, conf):
    # with many workers only the one with the lock does the checks
    lock_file = runner.lock(app.config['DB'] + '.lock')
    if lock_file is None:
        return None
    scheduler = BackgroundScheduler(timezone='UTC')
    scheduler.lock_file = lock_file
    scheduler.add_job(run, 'interval', args=[app, conf], seconds=runner.TICK,
                      max_instances=1, coalesce=True,
                      next_run_time=datetime.utcnow())
    scheduler.add_job(clean, 'interval', args=[app, conf], hours=1,
                      max_instances=1, coalesce=True,
                      next_run_time=datetime.utcnow())
    scheduler.start()
    atexit.register(scheduler.shutdown, wait=False)
    return scheduler


def beat(app):
    # the time of the file tells all workers that the checks are running
    os.utime(app.config['DB'] + '.lock')


def is_running(app):
    try:
        age = time.time() - os.path.getmtime(app.config['DB'] + '.lock')
    except OSError:
        return False
    return age < MAX_SILENCE


def run(app, conf):
    with app.app_context():
        try:
            beat(app)
            for site, last in runner.run(conf, list(runner.due_sites())):
                beat(app)
        except Exception:
            app.logger.exception('checks stopped')


def clean(app, conf):
    with app.app_context():
        try:
            totals.run(conf)
        except Exception:
            app.logger.exception('daily totals stopped')
