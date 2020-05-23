import fcntl
import logging
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from queue import Queue

from flask import current_app
from flask.logging import default_handler

from pingboard import alerts, store
from pingboard.checks import check_twice
from pingboard.models import utc_now

# seconds between two looks for sites to check
TICK = 30
WORKERS = 10
# be nice to small servers with many sites
MAX_PER_HOST = 2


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


def make_lanes(sites):
    # sites in one lane are checked one after the other
    hosts = defaultdict(list)
    for site in sites:
        hosts[site.host()].append(site)
    lanes = []
    for same_host in hosts.values():
        lanes += [same_host[n::MAX_PER_HOST] for n in range(MAX_PER_HOST)]
    return [lane for lane in lanes if lane]


def run_lane(lane, allow_private, results):
    for site_id, target in lane:
        try:
            results.put((site_id, check_twice(target, allow_private)))
        except Exception as e:
            results.put((site_id, e))


def check_all(sites, allow_private):
    results = Queue()
    by_id = {site.id: site for site in sites}
    with ThreadPoolExecutor(WORKERS) as pool:
        for lane in make_lanes(sites):
            # threads get only plain data, the database stays in this one
            lane = [(site.id, site.target()) for site in lane]
            pool.submit(run_lane, lane, allow_private, results)
        for _ in sites:
            site_id, result = results.get()
            if isinstance(result, Exception):
                raise result
            yield by_id[site_id], result


def run(conf, sites):
    broken = set()
    for site, result in check_all(sites, bool(conf.get('allow_private'))):
        last = store.save_check(site, result)
        if not last.ok:
            current_app.logger.warning('%s is down: %s', site.name, last.error)
        store.save_outage(site, last)
        yield site, last
        alerts.notify(conf, site, broken)
