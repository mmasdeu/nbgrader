# coding: utf-8

import os
import pytest
import tempfile
import shutil
import zipfile

from nbformat.v4 import new_output
from os.path import join
from setuptools.archive_util import UnrecognizedFormat


from ... import utils
from .. import (
    create_code_cell,
    create_grade_cell, create_solution_cell,
    create_grade_and_solution_cell)

from .conftest import notwindows

@pytest.fixture
def temp_cwd(request):
    orig_dir = os.getcwd()
    path = tempfile.mkdtemp()
    os.chdir(path)

    def fin():
        os.chdir(orig_dir)
        shutil.rmtree(path)
    request.addfinalizer(fin)

    return path


def test_is_grade():
    cell = create_code_cell()
    assert not utils.is_grade(cell)
    cell.metadata['nbgrader'] = {}
    assert not utils.is_grade(cell)
    cell.metadata['nbgrader']['grade'] = False
    assert not utils.is_grade(cell)
    cell.metadata['nbgrader']['grade'] = True
    assert utils.is_grade(cell)


def test_is_solution():
    cell = create_code_cell()
    assert not utils.is_solution(cell)
    cell.metadata['nbgrader'] = {}
    assert not utils.is_solution(cell)
    cell.metadata['nbgrader']['solution'] = False
    assert not utils.is_solution(cell)
    cell.metadata['nbgrader']['solution'] = True
    assert utils.is_solution(cell)


def test_is_locked():
    cell = create_code_cell()
    assert not utils.is_locked(cell)
    cell.metadata['nbgrader'] = dict(solution=True, grade=False, locked=False)
    assert not utils.is_locked(cell)

    cell = create_code_cell()
    assert not utils.is_locked(cell)
    cell.metadata['nbgrader'] = dict(solution=True, grade=True, locked=False)
    assert not utils.is_locked(cell)

    cell = create_code_cell()
    assert not utils.is_locked(cell)
    cell.metadata['nbgrader'] = dict(solution=True, grade=False, locked=True)
    assert not utils.is_locked(cell)

    cell = create_code_cell()
    assert not utils.is_locked(cell)
    cell.metadata['nbgrader'] = dict(solution=True, grade=True, locked=True)
    assert not utils.is_locked(cell)

    cell = create_code_cell()
    assert not utils.is_locked(cell)
    cell.metadata['nbgrader'] = dict(solution=False, grade=True, locked=False)
    assert utils.is_locked(cell)

    cell = create_code_cell()
    assert not utils.is_locked(cell)
    cell.metadata['nbgrader'] = dict(solution=False, grade=True, locked=True)
    assert utils.is_locked(cell)

    cell = create_code_cell()
    assert not utils.is_locked(cell)
    cell.metadata['nbgrader'] = dict(solution=False, grade=False, locked=True)
    assert utils.is_locked(cell)

    assert utils.is_locked(cell)
    cell = create_code_cell()
    assert not utils.is_locked(cell)
    cell.metadata['nbgrader'] = dict(solution=False, grade=False, locked=False)
    assert not utils.is_locked(cell)


def test_determine_grade_code_grade():
    cell = create_grade_cell('print("test")', "code", "foo", 10)
    cell.outputs = []
    assert utils.determine_grade(cell) == (10, 10)

    cell.outputs = [new_output('error', ename="NotImplementedError", evalue="", traceback=["error"])]
    assert utils.determine_grade(cell) == (0, 10)


def test_determine_grade_markdown_grade():
    cell = create_grade_cell('test', "markdown", "foo", 10)
    assert utils.determine_grade(cell) == (None, 10)


def test_determine_grade_solution():
    cell = create_solution_cell('test', "code", "foo")
    with pytest.raises(ValueError):
        utils.determine_grade(cell)

    cell = create_solution_cell('test', "markdown", "foo")
    with pytest.raises(ValueError):
        utils.determine_grade(cell)


def test_determine_grade_code_grade_and_solution():
    cell = create_grade_and_solution_cell('test', "code", "foo", 10)
    cell.metadata.nbgrader['checksum'] = utils.compute_checksum(cell)
    cell.outputs = []
    assert utils.determine_grade(cell) == (0, 10)

    cell.outputs = [new_output('error', ename="NotImplementedError", evalue="", traceback=["error"])]
    cell.source = 'test!'
    assert utils.determine_grade(cell) == (None, 10)

def test_get_partial_grade():
    # test single value in list
    test_data = { "data": { "text/plain": [ "0.6" ] } }
    assert utils.get_partial_grade(test_data,1.0) == 0.6

    # test single value not in list
    test_data = { "data": { "text/plain": "6.0" } }
    assert utils.get_partial_grade(test_data,10.0) == 6.0

    # test zero
    test_data = { "data": { "text/plain": [ "0.0" ] } }
    assert utils.get_partial_grade(test_data,1.0) == 0.0

    # test string in list, should assume partial credit not intended
    test_data = { "data": { "text/plain": [ "'this is a string'" ] } }
    assert utils.get_partial_grade(test_data,2.0) == 2.0

    # test returning too many points: capped to the maximum
    test_data = { "data": { "text/plain": [ "2.0" ] } }
    assert utils.get_partial_grade(test_data, 1.0) == 1.0

    test_data = { "fake_key": 4 }
    with pytest.raises(KeyError):
        utils.get_partial_grade(test_data, 2.0)

def test_determine_grade_code_partial_credit():
    # create grade cell with max_points == 5
    cell = create_grade_cell('test', "code", "foo", 5)

    # simple case when output between 0 and max_points
    test_data = {
        "text/plain": "3"
        }
    cell.outputs = [new_output(
        output_type="execute_result",
        execution_count=1,
        data=test_data)
        ]
    assert utils.determine_grade(cell) == (3,5)

    # should give error when partial_credit > max_grade
    cell.outputs = []
    test_data = {
        "text/plain": "5.5"
        }
    cell.outputs = [new_output(
        output_type="execute_result",
        execution_count=1,
        data=test_data)
        ]
    assert utils.determine_grade(cell) == (5, 5)

    # returns max_points if output is a list
    cell.outputs = []
    test_data = {
        "text/plain": [ "0.5", "abc" ]
        }
    cell.outputs = [new_output(
        output_type="execute_result",
        execution_count=1,
        data=test_data)
        ]
    assert utils.determine_grade(cell) == (5,5)

def test_determine_grade_markdown_grade_and_solution():
    cell = create_grade_and_solution_cell('test', "markdown", "foo", 10)
    cell.metadata.nbgrader['checksum'] = utils.compute_checksum(cell)
    assert utils.determine_grade(cell) == (0, 10)

    cell = create_grade_and_solution_cell('test', "markdown", "foo", 10)
    cell.source = 'test!'
    assert utils.determine_grade(cell) == (None, 10)


def test_compute_checksum_identical():
    # is the same for two identical cells?
    cell1 = create_grade_cell("hello", "code", "foo", 1)
    cell2 = create_grade_cell("hello", "code", "foo", 1)
    assert utils.compute_checksum(cell1) == utils.compute_checksum(cell2)

    cell1 = create_solution_cell("hello", "code", "foo")
    cell2 = create_solution_cell("hello", "code", "foo")
    assert utils.compute_checksum(cell1) == utils.compute_checksum(cell2)


def test_compute_checksum_cell_type():
    # does the cell type make a difference?
    cell1 = create_grade_cell("hello", "code", "foo", 1)
    cell2 = create_grade_cell("hello", "markdown", "foo", 1)
    assert utils.compute_checksum(cell1) != utils.compute_checksum(cell2)

    cell1 = create_solution_cell("hello", "code", "foo")
    cell2 = create_solution_cell("hello", "markdown", "foo")
    assert utils.compute_checksum(cell1) != utils.compute_checksum(cell2)


def test_compute_checksum_whitespace():
    # does whitespace make no difference?
    cell1 = create_grade_cell("hello", "code", "foo", 1)
    cell2 = create_grade_cell("hello ", "code", "foo", 1)
    assert utils.compute_checksum(cell1) != utils.compute_checksum(cell2)

    cell1 = create_grade_cell("hello", "markdown", "foo", 1)
    cell2 = create_grade_cell("hello ", "markdown", "foo", 1)
    assert utils.compute_checksum(cell1) != utils.compute_checksum(cell2)

    cell1 = create_solution_cell("hello", "code", "foo")
    cell2 = create_solution_cell("hello ", "code", "foo")
    assert utils.compute_checksum(cell1) != utils.compute_checksum(cell2)

    cell1 = create_solution_cell("hello", "markdown", "foo")
    cell2 = create_solution_cell("hello ", "markdown", "foo")
    assert utils.compute_checksum(cell1) != utils.compute_checksum(cell2)


def test_compute_checksum_source():
    # does the source make a difference?
    cell1 = create_grade_cell("print('hello')", "code", "foo", 1)
    cell2 = create_grade_cell("print( 'hello' )", "code", "foo", 1)
    assert utils.compute_checksum(cell1) != utils.compute_checksum(cell2)

    cell1 = create_grade_cell("print('hello')", "code", "foo", 1)
    cell2 = create_grade_cell("print( 'hello!' )", "code", "foo", 1)
    assert utils.compute_checksum(cell1) != utils.compute_checksum(cell2)

    cell1 = create_grade_cell("print('hello')", "markdown", "foo", 1)
    cell2 = create_grade_cell("print( 'hello' )", "markdown", "foo", 1)
    assert utils.compute_checksum(cell1) != utils.compute_checksum(cell2)

    cell1 = create_solution_cell("print('hello')", "code", "foo")
    cell2 = create_solution_cell("print( 'hello' )", "code", "foo")
    assert utils.compute_checksum(cell1) != utils.compute_checksum(cell2)

    cell1 = create_solution_cell("print('hello')", "code", "foo")
    cell2 = create_solution_cell("print( 'hello!' )", "code", "foo")
    assert utils.compute_checksum(cell1) != utils.compute_checksum(cell2)

    cell1 = create_solution_cell("print('hello')", "markdown", "foo")
    cell2 = create_solution_cell("print( 'hello' )", "markdown", "foo")
    assert utils.compute_checksum(cell1) != utils.compute_checksum(cell2)


def test_compute_checksum_points():
    # does the number of points make a difference (only for grade cells)?
    cell1 = create_grade_cell("hello", "code", "foo", 2)
    cell2 = create_grade_cell("hello", "code", "foo", 1)
    assert utils.compute_checksum(cell1) != utils.compute_checksum(cell2)

    cell1 = create_grade_cell("hello", "code", "foo", 2)
    cell2 = create_grade_cell("hello", "code", "foo", 1)
    cell1.metadata.nbgrader["grade"] = False
    cell2.metadata.nbgrader["grade"] = False
    assert utils.compute_checksum(cell1) == utils.compute_checksum(cell2)


def test_compute_checksum_grade_id():
    # does the grade id make a difference (only for grade cells)?
    cell1 = create_grade_cell("hello", "code", "foo", 1)
    cell2 = create_grade_cell("hello", "code", "bar", 1)
    assert utils.compute_checksum(cell1) != utils.compute_checksum(cell2)

    cell1 = create_grade_cell("hello", "code", "foo", 1)
    cell2 = create_grade_cell("hello", "code", "bar", 1)
    cell1.metadata.nbgrader["grade"] = False
    cell2.metadata.nbgrader["grade"] = False
    assert utils.compute_checksum(cell1) != utils.compute_checksum(cell2)


def test_compute_checksum_grade_cell():
    # does it make a difference if grade=True?
    cell1 = create_grade_cell("hello", "code", "foo", 1)
    cell2 = create_grade_cell("hello", "code", "foo", 1)
    cell2.metadata.nbgrader["grade"] = False
    assert utils.compute_checksum(cell1) != utils.compute_checksum(cell2)


def test_compute_checksum_solution_cell():
    # does it make a difference if solution=True?
    cell1 = create_solution_cell("hello", "code", "foo")
    cell2 = create_solution_cell("hello", "code", "foo")
    cell2.metadata.nbgrader["solution"] = False
    assert utils.compute_checksum(cell1) != utils.compute_checksum(cell2)


def test_compute_checksum_utf8():
    utils.compute_checksum(create_solution_cell("\u03b8", "markdown", "foo"))
    utils.compute_checksum(create_solution_cell(u'$$\\int^\u221e_0 x^2dx$$', "markdown", "foo"))

def test_ignore_patterns(temp_cwd):
    dir = "foo"
    os.mkdir(dir)
    files = ["foo.txt", "long.txt", "truc.png"]
    for file in files:
        with open(join(dir, file), "w") as fh:
            fh.write("bar")
            if file == "long.txt":
                fh.write("x"*2000)
    os.mkdir(join(dir,"foo"))
    files.append("foo")
    assert utils.ignore_patterns(exclude=["foo*"])(dir, files) == ["foo.txt", "foo"]
    assert utils.ignore_patterns(include=["*.txt"])(dir, files) == ["truc.png"]
    assert utils.ignore_patterns(exclude=["foo.*"], include=["*.txt"])(dir, files) == ['foo.txt', 'truc.png']
    assert utils.ignore_patterns(max_file_size=2)(dir, files) == ["long.txt"]

def test_is_ignored(temp_cwd):
    os.mkdir("foo")
    with open(join("foo", "bar.txt"), "w") as fh:
        fh.write("bar")

    assert not utils.is_ignored("foo")
    assert utils.is_ignored(join("foo", "bar.txt"), ["*.txt"])
    assert utils.is_ignored(join("foo", "bar.txt"), ["bar.txt"])
    assert utils.is_ignored(join("foo", "bar.txt"), ["*"])
    assert not utils.is_ignored(join("foo", "bar.txt"), ["*.csv"])
    assert not utils.is_ignored(join("foo", "bar.txt"), ["foo"])
    assert not utils.is_ignored(join("foo", "bar.txt"), [join("foo", "*")])


def test_find_all_files(temp_cwd):
    os.makedirs(join("foo", "bar", "quux"))
    with open(join("foo", "baz.txt"), "w") as fh:
        fh.write("baz")
    with open(join("foo", "bar", "baz.txt"), "w") as fh:
        fh.write("baz")
    with open(join("foo", "bar", "quux", "baz.txt"), "w") as fh:
        fh.write("baz")

    assert utils.find_all_files("foo") == [
        join("foo", "baz.txt"),
        join("foo", "bar", "baz.txt"),
        join("foo", "bar", "quux", "baz.txt")]
    assert utils.find_all_files("foo", ["bar"]) == [join("foo", "baz.txt")]
    assert utils.find_all_files("foo", ["quux"]) == [
        join("foo", "baz.txt"),
        join("foo", "bar", "baz.txt")]
    assert utils.find_all_files(join("foo", "bar")) == [
        join("foo", "bar", "baz.txt"),
        join("foo", "bar", "quux", "baz.txt")]
    assert utils.find_all_files(join("foo", "bar"), ["*.txt"]) == []
    assert utils.find_all_files(".") == [
        join(".", "foo", "baz.txt"),
        join(".", "foo", "bar", "baz.txt"),
        join(".", "foo", "bar", "quux", "baz.txt")]
    assert utils.find_all_files(".", ["bar"]) == [join(".", "foo", "baz.txt")]
    assert utils.find_all_files(".", ["quux"]) == [
        join(".", "foo", "baz.txt"),
        join(".", "foo", "bar", "baz.txt")]


def test_unzip_invalid_ext(temp_cwd):
    with open(join("baz.txt"), "w") as fh:
        pass
    with pytest.raises(ValueError):
        utils.unzip("baz.txt", os.getcwd())


def test_unzip_bad_zip(temp_cwd):
    with open(join("baz.zip"), "wb") as fh:
        pass
    with pytest.raises(UnrecognizedFormat):
        utils.unzip("baz.zip", os.getcwd())


def test_unzip_no_output_path(temp_cwd):
    with open(join("baz.zip"), "wb") as fh:
        pass
    out = os.path.join(os.getcwd(), "blarg")
    with pytest.raises(OSError):
        utils.unzip("baz.zip", out)


def test_unzip_create_own_folder(temp_cwd):
    with open(join("foo.txt"), "w") as fh:
        fh.write("foo")
    with zipfile.ZipFile("baz.zip", "w") as fh:
        fh.write("foo.txt")

    utils.unzip("baz.zip", os.getcwd())
    assert not os.path.isdir("baz")

    utils.unzip("baz.zip", os.getcwd(), create_own_folder=True)
    assert os.path.isdir("baz")
    assert os.path.isfile(os.path.join("baz", "foo.txt"))


def test_unzip_tree(temp_cwd):
    with open(join("foo.txt"), "w") as fh:
        fh.write("foo")

    with zipfile.ZipFile("baz.zip", "w") as fh:
        fh.write("foo.txt", os.path.join("bar", "foo.txt"))
        fh.write("foo.txt")

    with zipfile.ZipFile("data.zip", "w") as fh:
        fh.write("foo.txt", os.path.join("bar", "foo.txt"))
        fh.write("foo.txt")
        fh.write("baz.zip")  # must also get unzipped

    utils.unzip("data.zip", os.getcwd(), create_own_folder=True, tree=True)
    assert os.path.isdir("data")
    assert os.path.isdir(os.path.join("data", "baz"))
    assert os.path.isdir(os.path.join("data", "bar"))
    assert os.path.isdir(os.path.join("data", "baz", "bar"))
    assert os.path.isfile(os.path.join("data", "baz", "bar", "foo.txt"))

@notwindows
def test_get_username():
    assert utils.get_username() == os.environ["USER"]
    # Can't test get_username's support for JUPYTERHUB_USER, as
    # this would require actually running the tests as 'jovyan'.


def _partial(text, max_points=2.0, unparseable="full"):
    data = {"data": {"text/plain": text}}
    return utils.get_partial_grade(data, max_points, unparseable=unparseable)


@pytest.mark.parametrize("text, expected", [
    ("True", 2.0),
    ("False", 0.0),
    ("np.True_", None),
    ("np.float64(0.5)", 0.5),
    ("np.float32(1.5)", 1.5),
    ("np.int64(2)", 2.0),
    ("np.bool_(True)", 2.0),
    ("np.bool_(False)", 0.0),
    ("  1.25\n", 1.25),
    ("inf", 2.0),
    ("1e9", 2.0),
])
def test_get_partial_grade_readable(text, expected):
    if expected is None:
        # np.True_ is not a documented form: handled as unreadable
        assert _partial(text, unparseable="manual") is None
    else:
        assert _partial(text, unparseable="manual") == expected


@pytest.mark.parametrize("text", ["-1", "nan", "-inf", "'a string'", "None", "[1, 2]", "np.float64(abc)"])
def test_get_partial_grade_unparseable(text):
    assert _partial(text, unparseable="full") == 2.0
    assert _partial(text, unparseable="zero") == 0.0
    assert _partial(text, unparseable="manual") is None


def test_get_partial_grade_score_mime_type():
    mime = utils.SCORE_MIME_TYPE
    assert utils.get_partial_grade({"data": {mime: {"score": 1.5}}}, 2.0) == 1.5
    assert utils.get_partial_grade({"data": {mime: 1}}, 2.0) == 1.0
    assert utils.get_partial_grade({"data": {mime: '{"score": 0.5}'}}, 2.0) == 0.5
    # it wins over the text representation
    assert utils.get_partial_grade({"data": {mime: {"score": 1.0}, "text/plain": "np.float64(2)"}}, 2.0) == 1.0
    # an unusable score follows the unparseable setting; no text/plain is needed
    assert utils.get_partial_grade({"data": {mime: {"score": "x"}}}, 2.0, unparseable="manual") is None
    assert utils.get_partial_grade({"data": {mime: {"score": 5}}}, 2.0) == 2.0


def test_determine_grade_unparseable_manual():
    cell = create_grade_cell('test', "code", "foo", 5)
    cell.outputs = [new_output(output_type="execute_result", execution_count=1,
                               data={"text/plain": "'oops'"})]
    assert utils.determine_grade(cell) == (5, 5)
    assert utils.determine_grade(cell, unparseable="manual") == (None, 5)
    assert utils.determine_grade(cell, unparseable="zero") == (0.0, 5)


def test_stderr_output_and_fail_on_stderr():
    cell = create_grade_cell('test', "code", "foo", 2)
    cell.outputs = [new_output(output_type="stream", name="stderr", text="DeprecationWarning: x\n")]
    assert utils.has_failed(cell)
    assert not utils.has_failed(cell, fail_on_stderr=False)
    assert utils.determine_grade(cell) == (0, 2)
    assert utils.determine_grade(cell, fail_on_stderr=False) == (2, 2)

    # errors always count
    cell.outputs.append(new_output(output_type="error", ename="ValueError", evalue="", traceback=["x"]))
    assert utils.has_failed(cell, fail_on_stderr=False)
    assert utils.determine_grade(cell, fail_on_stderr=False) == (0, 2)


@pytest.mark.parametrize("name, valid", [
    ("ps1", True), ("Problem_Set-2", True), ("a", True), ("2024", True),
    ("", False), (" ps1", False), ("ps 1", False), ("ps+1", False), ("ps1/", False),
    ("../x", False), ("ps1.2", False), ("pseté", False), ("ps1\n", False), (None, False),
])
def test_is_valid_assignment_name(name, valid):
    assert utils.is_valid_assignment_name(name) == valid


@pytest.mark.parametrize("duedate, timezone, expected", [
    ("2017-07-05T12:22", "Europe/Madrid", "2017-07-05 10:22:00"),    # summer time (UTC+2)
    ("2017-01-05T12:22", "Europe/Madrid", "2017-01-05 11:22:00"),    # winter time (UTC+1)
    ("2017-07-05T12:22", "America/Los_Angeles", "2017-07-05 19:22:00"),
    ("2017-07-05T12:22", "UTC", "2017-07-05 12:22:00"),
    ("2017-07-05T12:22", "+0200", "2017-07-05 10:22:00"),
    ("2017-07-05T12:22", "-0330", "2017-07-05 15:52:00"),
    ("2017-07-05T12:22", None, "2017-07-05 12:22:00"),
    ("2017-07-05T12:22", "", "2017-07-05 12:22:00"),
])
def test_build_duedate(duedate, timezone, expected):
    assert str(utils.parse_utc(utils.build_duedate(duedate, timezone))) == expected


def test_build_duedate_without_date():
    assert utils.build_duedate(None, "Europe/Madrid") is None
    assert utils.build_duedate("", "Europe/Madrid") is None


@pytest.mark.parametrize("duedate, timezone", [
    ("2017-07-05T12:22", "Mars/Olympus_Mons"),
    ("2017-07-05T12:22", "Madrid"),
    ("not a date", "UTC"),
    ("2017-13-45T12:22", "UTC"),
])
def test_build_duedate_invalid(duedate, timezone):
    with pytest.raises(ValueError):
        utils.build_duedate(duedate, timezone)


@pytest.mark.parametrize("a, b, same", [
    ("# YOUR CODE HERE\nraise NotImplementedError()", "# YOUR CODE HERE\nraise NotImplementedError()", True),
    ("# YOUR CODE HERE\nraise NotImplementedError()", "# YOUR CODE HERE  \n\n   raise   NotImplementedError()\n\n", True),
    ("  x = 1", "x = 1", True),
    ("x = 1\ny = 2", "x = 1\n\ny = 2", True),
    ("x = 1", "x=1", False),
    ("x = 1", "x = 2", False),
    ("", "   \n \n", True),
    ("YOUR ANSWER HERE", "YOUR ANSWER HERE !", False),
])
def test_normalize_source(a, b, same):
    assert (utils.normalize_source(a) == utils.normalize_source(b)) == same


def test_is_unanswered():
    cell = create_solution_cell("# YOUR CODE HERE", "code", "foo")
    cell.metadata.nbgrader["checksum"] = utils.compute_checksum(cell)
    stub = cell.source
    assert utils.is_unanswered(cell)
    assert utils.is_unanswered(cell, stub)

    # whitespace added: the checksum no longer matches, the stub still does
    cell.source = "# YOUR CODE HERE   \n\n"
    assert not utils.is_unanswered(cell)
    assert utils.is_unanswered(cell, stub)

    # a real answer
    cell.source = "x = 1"
    assert not utils.is_unanswered(cell, stub)


def test_determine_grade_solution_cell_with_whitespace_changes():
    cell = create_grade_and_solution_cell("YOUR ANSWER HERE", "markdown", "foo", 3)
    cell.metadata.nbgrader["checksum"] = utils.compute_checksum(cell)
    stub = cell.source
    cell.source = "YOUR  ANSWER HERE\n\n"
    assert utils.determine_grade(cell) == (None, 3)           # without the stub: manual grading
    assert utils.determine_grade(cell, stub_source=stub) == (0, 3)
    cell.source = "my answer"
    assert utils.determine_grade(cell, stub_source=stub) == (None, 3)


def test_get_partial_grade_negative_scores():
    """An explicit score (score MIME type) can be a penalty, down to minus the points."""
    mime = utils.SCORE_MIME_TYPE
    assert utils.get_partial_grade({"data": {mime: {"score": -0.5}}}, 2.0) == -0.5
    assert utils.get_partial_grade({"data": {mime: -2}}, 2.0) == -2.0
    # below minus the points: capped
    assert utils.get_partial_grade({"data": {mime: {"score": -5}}}, 2.0) == -2.0
    # a negative number that is only displayed is still a mistake
    assert utils.get_partial_grade({"data": {"text/plain": "-1"}}, 2.0, unparseable="manual") is None
    assert utils.get_partial_grade({"data": {"text/plain": "-1"}}, 2.0, unparseable="zero") == 0.0


def test_get_partial_grade_fraction():
    """A score can be a fraction of the points of the cell."""
    mime = utils.SCORE_MIME_TYPE
    assert utils.get_partial_grade({"data": {mime: {"fraction": 0.5}}}, 4.0) == 2.0
    assert utils.get_partial_grade({"data": {mime: {"fraction": -0.25}}}, 4.0) == -1.0
    assert utils.get_partial_grade({"data": {mime: {"fraction": 3}}}, 4.0) == 4.0
    assert utils.get_partial_grade({"data": {mime: {"fraction": -3}}}, 4.0) == -4.0
    assert utils.get_partial_grade({"data": {mime: {"fraction": "x"}}}, 4.0, unparseable="manual") is None


def test_determine_grade_penalty():
    cell = create_grade_cell('test', "code", "foo", 3)
    cell.outputs = [new_output(output_type="display_data",
                               data={utils.SCORE_MIME_TYPE: {"fraction": -0.5}})]
    assert utils.determine_grade(cell) == (-1.5, 3)
