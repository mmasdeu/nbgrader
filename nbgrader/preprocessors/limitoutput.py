from . import NbGraderPreprocessor

from traitlets import Integer
from nbformat.notebooknode import NotebookNode
from nbconvert.exporters.exporter import ResourcesDict
from typing import Tuple


class LimitOutput(NbGraderPreprocessor):
    """Preprocessor for limiting cell output"""

    max_lines = Integer(
        1000,
        help="maximum number of lines of output (-1 means no limit)"
    ).tag(config=True)

    max_traceback = Integer(
        100,
        help="maximum number of traceback lines (-1 means no limit)"
    ).tag(config=True)

    max_stderr_lines = Integer(
        100,
        help=(
            "maximum number of lines of output on stderr, counted separately from "
            "stdout (-1 means no limit). At least one line of stderr is always kept, "
            "because output on stderr can mean that a test failed."
        )
    ).tag(config=True)

    def _limit_stream_output(self, cell: NotebookNode) -> NotebookNode:
        if cell.cell_type != "code":
            return cell

        limits = {
            "stdout": self.max_lines,
            "stderr": self.max_stderr_lines if self.max_stderr_lines == -1 else max(1, self.max_stderr_lines)
        }
        if all(limit == -1 for limit in limits.values()):
            return cell

        # stdout and stderr are limited separately, so that a lot of output on
        # stdout can never hide the output on stderr
        lengths = {"stdout": 0, "stderr": 0}
        new_outputs = []
        for output in cell.outputs:
            if output.output_type == 'stream':
                name = output.name if output.name in lengths else "stdout"
                limit = limits[name]
                if limit != -1:
                    if lengths[name] == limit:
                        continue

                    text = output.text.split("\n")
                    if (len(text) + lengths[name]) > limit:
                        text = text[:(limit - lengths[name] - 1)]
                        text.append("... Output truncated ...")

                    lengths[name] += len(text)
                    output.text = "\n".join(text)

            new_outputs.append(output)

        cell.outputs = new_outputs
        return cell

    def _limit_traceback(self, cell: NotebookNode) -> NotebookNode:
        if self.max_traceback == -1 or cell.cell_type != "code":
            return cell

        for output in cell.outputs:
            if output.output_type == "error":
                if len(output.traceback) > self.max_traceback:
                    start = int(self.max_traceback / 2)
                    end = self.max_traceback - start - 1
                    tb = output.traceback[:start]
                    tb.append("... Traceback truncated ...")
                    tb.extend(output.traceback[-end:])
                    output.traceback = tb

        return cell

    def preprocess_cell(self,
                        cell: NotebookNode,
                        resources: ResourcesDict,
                        cell_index: int
                        ) -> Tuple[NotebookNode, ResourcesDict]:
        cell = self._limit_stream_output(cell)
        cell = self._limit_traceback(cell)
        return cell, resources
