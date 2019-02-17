import os
import re
import shutil
import sqlite3
from datetime import datetime

NAME = re.compile(r'pingboard-\d{4}-\d{2}-\d{2}-\d{6}\.db$')


class BackupError(Exception):
    pass


def backup(db_path, folder, keep=None, now=None):
    now = now or datetime.now()
    name = now.strftime('pingboard-%Y-%m-%d-%H%M%S.db')
    path = os.path.join(folder, name)
    part = path + '.part'
    if not os.path.exists(db_path):
        raise BackupError(f'no database at {db_path}')
    try:
        # only the owner can read it
        os.close(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
        try:
            copy(db_path, part)
            test(part)
            os.rename(part, path)
        finally:
            if os.path.exists(part):
                os.remove(part)
        if keep:
            delete_old(folder, keep)
    except (OSError, sqlite3.Error) as e:
        raise BackupError(f'backup failed: {e}')
    return path


def copy(db_path, path):
    db = sqlite3.connect(db_path, timeout=30, isolation_level=None)
    try:
        # nobody can write to the file until the copy is done
        db.execute('begin immediate')
        shutil.copyfile(db_path, path)
    finally:
        db.close()


def test(path):
    db = sqlite3.connect(path)
    try:
        answer = db.execute('pragma quick_check').fetchone()[0]
    finally:
        db.close()
    if answer != 'ok':
        raise BackupError(f'the copy is broken: {answer}')


def delete_old(folder, keep):
    names = sorted(name for name in os.listdir(folder) if NAME.match(name))
    for name in names[:-keep]:
        os.remove(os.path.join(folder, name))
