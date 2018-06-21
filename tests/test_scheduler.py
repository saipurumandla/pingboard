from unittest import mock

from pingboard import app, scheduler


def test_only_one_scheduler(tmpdir):
    app.config['DB'] = str(tmpdir.join('test.db'))
    with mock.patch('pingboard.scheduler.BackgroundScheduler') as cls:
        first = scheduler.start(app, {})
        assert scheduler.start(app, {}) is None
    assert cls.return_value.start.call_count == 1
    first.lock_file.close()


def test_error_does_not_stop_the_job(database):
    with mock.patch('pingboard.scheduler.runner.run',
                    side_effect=RuntimeError('x')):
        with mock.patch.object(app.logger, 'exception') as log:
            scheduler.run(app, {})
    assert log.call_count == 1
