import os
from unittest import mock

from pingboard import scheduler


def test_only_one_scheduler(app):
    with mock.patch('pingboard.scheduler.BackgroundScheduler') as cls:
        first = scheduler.start(app, {})
        assert scheduler.start(app, {}) is None
    assert cls.return_value.start.call_count == 1
    first.lock_file.close()


def test_is_running(app):
    path = app.config['DB'] + '.lock'
    assert scheduler.is_running(app) is False
    open(path, 'w').close()
    os.utime(path, (1, 1))
    assert scheduler.is_running(app) is False
    scheduler.beat(app)
    assert scheduler.is_running(app) is True


def test_error_does_not_stop_the_job(app, database):
    open(app.config['DB'] + '.lock', 'w').close()
    with mock.patch('pingboard.scheduler.runner.run',
                    side_effect=RuntimeError('x')):
        with mock.patch.object(app.logger, 'exception') as log:
            scheduler.run(app, {})
    log.assert_called_once_with('checks stopped')
