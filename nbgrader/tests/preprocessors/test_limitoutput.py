import pytest
import os

from textwrap import dedent
from ...preprocessors import LimitOutput
from .base import BaseTestPreprocessor
from .. import create_code_cell, create_text_cell


@pytest.fixture
def preprocessor():
    return LimitOutput()


class TestLimitOutput(BaseTestPreprocessor):

    def test_long_output(self):
        nb = self._read_nb(os.path.join("files", "long-output.ipynb"))
        cell, = nb.cells
        output, = cell.outputs
        assert len(output.text.split("\n")) > 1000

        pp = LimitOutput()
        nb, resources = pp.preprocess(nb, {})

        cell, = nb.cells
        output, = cell.outputs
        assert len(output.text.split("\n")) == 1000

    def test_infinite_recursion(self):
        nb = self._read_nb(os.path.join("files", "infinite-recursion.ipynb"))

        pp = LimitOutput()
        nb, resources = pp.preprocess(nb, {})

        cell, = nb.cells
        output, = cell.outputs
        assert len(output.traceback) == 100

    def _stream_cell(self, *streams):
        from nbformat.v4 import new_output
        cell = create_code_cell()
        cell.outputs = [new_output("stream", name=name, text=text) for name, text in streams]
        return cell

    def test_stderr_survives_long_stdout(self):
        """A lot of output on stdout must not hide a later error on stderr."""
        cell = self._stream_cell(("stdout", "\n".join(str(i) for i in range(5000))),
                                 ("stderr", "Traceback: boom\n"))
        cell = LimitOutput()._limit_stream_output(cell)
        assert [o.name for o in cell.outputs] == ["stdout", "stderr"]
        assert len(cell.outputs[0].text.split("\n")) == 1000
        assert cell.outputs[1].text == "Traceback: boom\n"

    def test_stderr_limited_separately(self):
        pp = LimitOutput(max_stderr_lines=5)
        cell = self._stream_cell(("stderr", "\n".join(str(i) for i in range(50))),
                                 ("stderr", "more\n"), ("stdout", "hello\n"))
        cell = pp._limit_stream_output(cell)
        # the second stderr stream is dropped, but the first is kept (truncated)
        assert [o.name for o in cell.outputs] == ["stderr", "stdout"]
        assert len(cell.outputs[0].text.split("\n")) == 5
        assert cell.outputs[0].text.endswith("... Output truncated ...")
        assert cell.outputs[1].text == "hello\n"

    def test_at_least_one_stderr_line(self):
        pp = LimitOutput(max_stderr_lines=0)
        cell = self._stream_cell(("stderr", "a\nb\nc\n"))
        cell = pp._limit_stream_output(cell)
        assert len(cell.outputs) == 1
        assert cell.outputs[0].name == "stderr"

    def test_no_limits(self):
        pp = LimitOutput(max_lines=-1, max_stderr_lines=-1)
        text = "\n".join(str(i) for i in range(3000))
        cell = self._stream_cell(("stdout", text), ("stderr", text))
        cell = pp._limit_stream_output(cell)
        assert [o.text for o in cell.outputs] == [text, text]
