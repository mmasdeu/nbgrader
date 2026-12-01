import json
import os
import pytest

from ...metadata_update import upgraded_metadata
from ...nbgraderformat import SCHEMA_VERSION, ValidationError

FILES = os.path.join(os.path.dirname(__file__), "..", "ui-tests", "files")


def _load(name):
    with open(os.path.join(FILES, name)) as fh:
        return json.load(fh)


def test_old_notebook_is_upgraded_in_memory():
    notebook = _load("old-schema.ipynb")
    metadata, = upgraded_metadata(notebook)
    assert metadata["schema_version"] == SCHEMA_VERSION
    assert metadata["grade_id"] == "set_a"
    assert metadata["solution"] is True


def test_current_notebook_is_unchanged():
    notebook = _load("empty.ipynb")
    assert upgraded_metadata(notebook) == [None] * len(notebook["cells"])


def test_cells_without_metadata_give_none():
    notebook = _load("old-schema.ipynb")
    notebook["cells"].append({"cell_type": "markdown", "metadata": {}, "source": "x"})
    metadata = upgraded_metadata(notebook)
    assert metadata[0] is not None and metadata[1] is None


def test_invalid_metadata_is_reported():
    notebook = _load("old-schema.ipynb")
    notebook["cells"][0]["metadata"]["nbgrader"]["grade"] = "yes"
    with pytest.raises(ValidationError):
        upgraded_metadata(notebook)
