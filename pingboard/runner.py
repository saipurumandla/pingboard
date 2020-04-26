import fcntl
import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import timedelta

from flask import current_app
from flask.logging import default_handler

from pingboard import alerts, store
from pingboard.checks import check_site
from pingboard.models import utc_now

# seconds between two looks for sites to check
TICK = 30
WORKERS = 10


def setup_log():
    handler = logging.StreamHandler()
    formatter = logging.Formatter('%(asctime)s UTC %(levelname)s %(message)s',
                                  '%Y-%m-%d %H:%M:%S')
    formatter.converter = time.gmtime
    handler.setFormatter(formatter)
    # or every line is printed twice
    current_app.logger.removeHandler(default_handler)
    current_app.logger.addHandler(handler)


def lock(path):
    f = open(path, 'a')
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return None
    return f


def due_sites(now=None):
    now = now or utc_now()
    for site, last in store.current_status():
        if site.paused:
            continue
        # a check takes some time, so a bit earlier is also fine
        wait = timedelta(minutes=site.interval, seconds=-TICK // 2)
        if last is None or now - last.at >= wait:
            yield site


def run(conf, sites):
    broken = set()
    allow_private = bool(conf.get('allow_private'))
    with ThreadPoolExecutor(WORKERS) as pool:
        # threads get only plain data, the database stays in this one
        jobs = {pool.submit(check_site, site.target(), allow_private): site
                for site in sites}
        for job in as_completed(jobs):
            site = jobs[job]
            last = store.save_check(site, job.result())
            if not last.ok:
                current_app.logger.warning('%s is down: %s', site.name,
                                           last.error)
            store.save_outage(site, last)
            yield site, last
            alerts.notify(conf, site, broken)
