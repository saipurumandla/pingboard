import os
import shutil
import tempfile

import mock
from nose.tools import eq_

from pingboard import app, scheduler
from tests.base import DbTest


class TestScheduler(DbTest):

    def test_only_one_scheduler(self):
        folder = tempfile.mkdtemp()
        app.config['DB'] = os.path.join(folder, 'test.db')
        with mock.patch('pingboard.scheduler.BackgroundScheduler') as cls:
            first = scheduler.start(app, {})
            eq_(scheduler.start(app, {}), None)
        eq_(cls.return_value.start.call_count, 1)
        first.lock_file.close()
        shutil.rmtree(folder)

    def test_error_does_not_stop_the_job(self):
        with mock.patch('pingboard.scheduler.runner.run',
                        side_effect=RuntimeError('x')):
            with mock.patch.object(app.logger, 'exception') as log:
                scheduler.run(app, {})
        eq_(log.call_count, 1)
