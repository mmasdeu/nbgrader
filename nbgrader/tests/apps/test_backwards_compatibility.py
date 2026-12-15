"""Notebooks and gradebooks of an earlier nbgrader are used as they are, instead of stopping with a request to run
``nbgrader update`` or ``nbgrader db upgrade``."""
import glob
import json
import os
import shutil
import sqlite3

import nbformat
import pytest

from os.path import join

from ...api import Gradebook
from ...dbutil import _temp_alembic_ini, head_revision, upgrade_if_needed
from ...preprocessors.upgrademetadata import needs_upgrade, upgrade_notebook
from .. import run_nbgrader
from .base import BaseTestApp


def _downgrade(db_path):
    """Make the database look like one from before the column `cell_uid` was added."""
    from subprocess import check_call
    with _temp_alembic_ini("sqlite:///" + db_path) as ini:
        check_call(["alembic", "-c", ini, "downgrade", "-1"])


def _columns(db_path, table):
    with sqlite3.connect(db_path) as con:
        return [row[1] for row in con.execute("PRAGMA table_info({})".format(table))]


class TestOldGradebook(BaseTestApp):

    def _old_database(self, tmp_path):
        path = str(tmp_path / "gradebook.db")
        url = "sqlite:///" + path
        with Gradebook(url) as gb:
            gb.add_assignment("ps1")
            gb.add_student("foo", first_name="Foo")
        _downgrade(path)
        assert "cell_uid" not in _columns(path, "source_cell")
        return path, url

    def test_it_is_upgraded_after_a_copy(self, tmp_path):
        path, url = self._old_database(tmp_path)
        with Gradebook(url) as gb:
            # it works, and what was in it is still there
            assert [a.name for a in gb.assignments] == ["ps1"]
            assert gb.find_student("foo").first_name == "Foo"
        assert "cell_uid" in _columns(path, "source_cell")
        with sqlite3.connect(path) as con:
            assert con.execute("SELECT version_num FROM alembic_version").fetchone()[0] == head_revision()

        # the copy is the database as it was, and it was not touched again
        backups = glob.glob(path + ".bak-*")
        assert len(backups) == 1
        assert "cell_uid" not in _columns(backups[0], "source_cell")
        with Gradebook(url) as gb:
            pass
        assert glob.glob(path + ".bak-*") == backups

    def test_an_up_to_date_database_is_left_alone(self, tmp_path):
        url = "sqlite:///" + str(tmp_path / "gradebook.db")
        with Gradebook(url):
            pass
        with Gradebook(url):
            pass
        assert glob.glob(str(tmp_path / "*.bak-*")) == []

    def test_a_newer_database_is_left_alone(self, tmp_path):
        path = str(tmp_path / "gradebook.db")
        with Gradebook("sqlite:///" + path):
            pass
        with sqlite3.connect(path) as con:
            con.execute("UPDATE alembic_version SET version_num = 'fffffffffff0'")
        with Gradebook("sqlite:///" + path):      # not an error
            pass
        assert glob.glob(path + ".bak-*") == []
        with sqlite3.connect(path) as con:
            assert con.execute("SELECT version_num FROM alembic_version").fetchone()[0] == "fffffffffff0"

    def test_other_databases_are_not_upgraded_without_a_copy(self, tmp_path, caplog):
        """Only a SQLite file can be copied by nbgrader: for the rest it asks to do it by hand."""
        class Log:
            messages = []
            def warning(self, message, *args):
                self.messages.append(message % args)
        class Connection:
            pass
        import nbgrader.dbutil as dbutil
        monkey = pytest.MonkeyPatch()
        monkey.setattr(dbutil, "current_revision", lambda connection: "e43177bfe90b")
        try:
            log = Log()
            assert dbutil.upgrade_if_needed("postgresql://u@h/db", Connection(), log) is False
            assert "nbgrader db upgrade" in log.messages[0]
        finally:
            monkey.undo()

    def test_a_course_with_an_old_gradebook(self, db, course_dir):
        """autograde and the formgrader's API work on a gradebook from before this version."""
        path = db[len("sqlite:///"):]
        run_nbgrader(["db", "assignment", "add", "ps1", "--db", db])
        run_nbgrader(["db", "student", "add", "foo", "--db", db])
        _downgrade(path)
        self._copy_file(join("files", "test.ipynb"), join(course_dir, "source", "ps1", "p1.ipynb"))
        run_nbgrader(["generate_assignment", "ps1", "--db", db])
        assert "cell_uid" in _columns(path, "source_cell")           # upgraded when it was first used
        with Gradebook(db) as gb:
            assert gb.find_notebook("p1", "ps1").max_score > 0


class TestOldNotebooks(BaseTestApp):

    @pytest.mark.parametrize("name", ["test-v1.ipynb", "test-v2.ipynb"])
    def test_an_old_source_notebook(self, db, course_dir, name):
        run_nbgrader(["db", "assignment", "add", "ps1", "--db", db])
        source = join(course_dir, "source", "ps1", "p1.ipynb")
        self._copy_file(join("files", name), source)
        before = open(source, "rb").read()
        assert any(needs_upgrade(c) for c in nbformat.read(source, 4).cells)

        run_nbgrader(["generate_assignment", "ps1", "--db", db])       # used to stop: "run nbgrader update"

        # the source file is not changed; what was generated has the current format
        assert open(source, "rb").read() == before
        released = nbformat.read(join(course_dir, "release", "ps1", "p1.ipynb"), 4)
        versions = {c.metadata.nbgrader.schema_version for c in released.cells if c.metadata.get("nbgrader")}
        assert versions == {3}

    def test_an_old_submission(self, db, course_dir):
        """A student's notebook with metadata of an earlier version (from an assignment that was released then)."""
        run_nbgrader(["db", "assignment", "add", "ps1", "--db", db])
        run_nbgrader(["db", "student", "add", "foo", "--db", db])
        self._copy_file(join("files", "test.ipynb"), join(course_dir, "source", "ps1", "p1.ipynb"))
        run_nbgrader(["generate_assignment", "ps1", "--db", db])

        # the submission: the released notebook as an old nbgrader wrote it (version 2)
        submitted = join(course_dir, "submitted", "foo", "ps1", "p1.ipynb")
        os.makedirs(os.path.dirname(submitted))
        nb = nbformat.read(join(course_dir, "release", "ps1", "p1.ipynb"), 4)
        for cell in nb.cells:
            if cell.metadata.get("nbgrader"):
                cell.metadata.nbgrader.schema_version = 2
                cell.metadata.nbgrader.pop("task", None)
        nbformat.write(nb, submitted)

        run_nbgrader(["autograde", "ps1", "--db", db])                 # used to stop: "run nbgrader update"
        graded = nbformat.read(join(course_dir, "autograded", "foo", "ps1", "p1.ipynb"), 4)
        assert {c.metadata.nbgrader.schema_version for c in graded.cells if c.metadata.get("nbgrader")} == {3}
        untouched = nbformat.read(submitted, 4)
        assert {c.metadata.nbgrader.schema_version for c in untouched.cells if c.metadata.get("nbgrader")} == {2}

    def test_validate_an_old_notebook(self, course_dir):
        self._copy_file(join("files", "test-v2.ipynb"), "p1.ipynb")
        before = open("p1.ipynb", "rb").read()
        run_nbgrader(["validate", "p1.ipynb"])
        assert open("p1.ipynb", "rb").read() == before

    def test_the_helpers(self):
        nb = nbformat.read(join(os.path.dirname(__file__), "files", "test-v2.ipynb"), 4)
        count = upgrade_notebook(nb)
        assert count > 0
        assert upgrade_notebook(nb) == 0                                # idempotent
        assert not any(needs_upgrade(c) for c in nb.cells)
