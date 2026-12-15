"""Database utilities for nbgrader"""
# Based on jupyterhub.dbutil

import datetime
import functools
import os
import sys
import tempfile
import shutil

from contextlib import contextmanager
from subprocess import check_call
from typing import Iterator

_here = os.path.abspath(os.path.dirname(__file__))

ALEMBIC_INI_TEMPLATE_PATH = os.path.join(_here, 'alembic.ini')
ALEMBIC_DIR = os.path.join(_here, 'alembic')


def write_alembic_ini(alembic_ini: str = 'alembic.ini', db_url: str = 'sqlite:///gradebook.db') -> None:
    """Write a complete alembic.ini from our template.
    Parameters
    ----------
    alembic_ini: str
        path to the alembic.ini file that should be written.
    db_url: str
        The SQLAlchemy database url, e.g. `sqlite:///gradebook.db`.
    """
    with open(ALEMBIC_INI_TEMPLATE_PATH) as f:
        alembic_ini_tpl = f.read()

    with open(alembic_ini, 'w') as f:
        f.write(
            alembic_ini_tpl.format(
                alembic_dir=ALEMBIC_DIR,
                db_url=db_url,
            )
        )


@contextmanager
def _temp_alembic_ini(db_url: str) -> Iterator[str]:
    """Context manager for temporary JupyterHub alembic directory
    Temporarily write an alembic.ini file for use with alembic migration scripts.
    Context manager yields alembic.ini path.
    Parameters
    ----------
    db_url:
        The SQLAlchemy database url, e.g. `sqlite:///gradebook.db`.
    Returns
    -------
    alembic_ini:
        The path to the temporary alembic.ini that we have created.
        This file will be cleaned up on exit from the context manager.
    """
    td = tempfile.mkdtemp()
    try:
        alembic_ini = os.path.join(td, 'alembic.ini')
        write_alembic_ini(alembic_ini, db_url)
        yield alembic_ini
    finally:
        shutil.rmtree(td)


def upgrade(db_url, revision='head'):
    """Upgrade the given database to revision.
    db_url: str
        The SQLAlchemy database url, e.g. `sqlite:///gradebook.db`.
    revision: str [default: head]
        The alembic revision to upgrade to.
    """
    with _temp_alembic_ini(db_url) as alembic_ini:
        check_call(
            ['alembic', '-c', alembic_ini, 'upgrade', revision]
        )


def _alembic(*args):
    """Run an alembic command with a temporary alembic.ini"""
    with _temp_alembic_ini('sqlite:///gradebook.db') as alembic_ini:
        check_call(
            ['alembic', '-c', alembic_ini] + list(args)
        )


if __name__ == '__main__':
    _alembic(*sys.argv[1:])


@functools.lru_cache(maxsize=1)
def head_revision() -> str:
    """The newest revision of the gradebook database that this version of nbgrader knows."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    config = Config()
    config.set_main_option("script_location", ALEMBIC_DIR)
    return ScriptDirectory.from_config(config).get_current_head()


def current_revision(connection) -> "str | None":
    """The revision of an existing database (None if it records none, as a database that was not made by nbgrader)."""
    from sqlalchemy import inspect, text
    if "alembic_version" not in inspect(connection).get_table_names():
        return None
    row = connection.execute(text("SELECT version_num FROM alembic_version")).first()
    return row[0] if row else None


def sqlite_path(db_url: str) -> "str | None":
    """The file of a SQLite database url, or None for any other (and for a database in memory)."""
    from sqlalchemy.engine import make_url
    url = make_url(db_url)
    if url.get_backend_name() != "sqlite" or not url.database or url.database == ":memory:":
        return None
    return os.path.abspath(url.database)


def upgrade_if_needed(db_url: str, connection, log=None) -> bool:
    """Bring an existing gradebook up to date, so that a database from an earlier version of nbgrader keeps working
    (it used to need ``nbgrader db upgrade``). A SQLite database is copied first, to ``<file>.bak-<revision>-<time>``
    next to it, and then upgraded. Any other kind of database, one that records no revision and one that is newer than
    this nbgrader are left alone (the first with a warning: back it up and run ``nbgrader db upgrade``).

    Returns whether the database was upgraded."""
    current, head = current_revision(connection), head_revision()
    if current is None or current == head:
        return False
    # a revision that is not known is a newer database: nothing to do
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    config = Config()
    config.set_main_option("script_location", ALEMBIC_DIR)
    scripts = ScriptDirectory.from_config(config)
    try:
        scripts.get_revision(current)
    except Exception:
        return False
    path = sqlite_path(db_url)
    if path is None:
        if log:
            log.warning("The database is out of date (%s, the newest is %s): back it up and run `nbgrader db upgrade`",
                        current, head)
        return False
    backup = "{}.bak-{}-{}".format(path, current, datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
    shutil.copy2(path, backup)
    if log:
        log.warning("The gradebook %s is from an older nbgrader (%s): upgrading it to %s. A copy is in %s",
                    path, current, head, backup)
    connection.commit()
    upgrade(db_url)
    return True
