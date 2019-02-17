import os
import sqlite3
from datetime import datetime

import pytest

from pingboard.backup import BackupError, backup


@pytest.fixture
def db_path(tmpdir):
    path = str(tmpdir.join('test.db'))
    db = sqlite3.connect(path)
    db.execute('create table a (b)')
    db.execute('insert into a values (5)')
    db.commit()
    db.close()
    return path


@pytest.fixture
def folder(tmpdir):
    return str(tmpdir.mkdir('copies'))


def test_backup(db_path, folder):
    path = backup(db_path, folder, now=datetime(2019, 2, 17, 10, 0))
    assert os.listdir(folder) == ['pingboard-2019-02-17-100000.db']
    assert os.stat(path).st_mode & 0o777 == 0o600
    db = sqlite3.connect(path)
    assert db.execute('select b from a').fetchall() == [(5,)]
    db.close()


def test_keep(db_path, folder):
    open(os.path.join(folder, 'other.db'), 'w').close()
    for day in range(1, 5):
        backup(db_path, folder, keep=2, now=datetime(2019, 2, day))
    assert sorted(os.listdir(folder)) == [
        'other.db', 'pingboard-2019-02-03-000000.db',
        'pingboard-2019-02-04-000000.db']


def test_broken_database(tmpdir, folder):
    bad = tmpdir.join('bad.db')
    bad.write('not a database, only some text' * 100)
    for path in (str(bad), str(tmpdir.join('none.db'))):
        pytest.raises(BackupError, backup, path, folder)
    assert os.listdir(folder) == []


def test_missing_folder(db_path):
    pytest.raises(BackupError, backup, db_path, '/nope')
