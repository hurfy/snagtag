"""The JSON copy of a file's snags beside the .blend."""

import json
from pathlib import Path

import pytest

from snagtag.core import Author, Snag, SnagCopy, SnagError, SnagNumber, Status


def test_the_copy_goes_into_a_folder_named_after_the_blend(tmp_path: Path) -> None:
	blend = tmp_path / "house.blend"

	assert SnagCopy.path_for(str(blend)) == tmp_path / "house.snags" / "snags.json"


def test_an_unsaved_file_has_no_copy() -> None:
	assert SnagCopy.path_for("") is None


def test_the_copy_holds_every_snag_and_reads_back(tmp_path: Path) -> None:
	first = Snag(number=1, scene="Scene", objects=["Wall"])
	first.change(Author.USER, "2026-12-17T11:00", message="Gap")
	second = Snag(number=4, scene="Yard")
	second.change(Author.AGENT, "2026-12-17T12:00", status=Status.WIP)
	path = SnagCopy.path_for(str(tmp_path / "house.blend"))
	assert path is not None

	SnagCopy.write(path, [first, second])

	data = json.loads(path.read_text(encoding="utf-8"))
	assert data["version"] == 1
	assert [snag["name"] for snag in data["snags"]] == ["S1", "S4"]
	assert SnagCopy.read(path) == [first, second]


@pytest.mark.parametrize(("value", "number"), [("S12", 12), ("s3", 3), (" S7 ", 7), (5, 5)])
def test_a_snag_is_named_by_its_number_in_any_spelling(value: str | int, number: int) -> None:
	assert SnagNumber.parse(value) == number


@pytest.mark.parametrize("value", ["12a", "S", "", "S-1", 0, True])
def test_a_wrong_snag_name_says_how_to_write_one(value: str | int) -> None:
	with pytest.raises(SnagError, match="like 'S3'"):
		SnagNumber.parse(value)
