"""Where shots go and the PNG they are written as."""

import struct
import zlib
from pathlib import Path

import pytest

from snagtag.core import PngImage, ShotPath, SnagError


def test_shots_go_into_the_snags_folder_beside_the_blend(tmp_path: Path) -> None:
	blend = str(tmp_path / "house.blend")

	assert ShotPath.for_snag(blend, "S3") == tmp_path / "house.snags" / "shots" / "S3.png"
	assert ShotPath.for_snag(blend, "S3", orbit=-45.0) == tmp_path / "house.snags" / "shots" / "S3-orbit-45.png"
	assert ShotPath.for_snag(blend, "S3", orbit=12.5) == tmp_path / "house.snags" / "shots" / "S3-orbit12.5.png"
	assert (
		ShotPath.for_snag(blend, "S3", orbit=30.0, view=2)
		== tmp_path / "house.snags" / "shots" / "S3-view2-orbit30.png"
	)


def test_an_unsaved_file_gets_no_shot_and_is_asked_to_be_saved() -> None:
	with pytest.raises(SnagError, match="Save the .blend first: show\\(\\) writes shots beside it"):
		ShotPath.for_snag("", "S3")


def test_the_png_holds_the_pixels_top_row_first(tmp_path: Path) -> None:
	red, blue = bytes((255, 0, 0, 255)), bytes((0, 0, 255, 128))
	bottom_up = red * 2 + blue * 2
	path = tmp_path / "shots" / "S1.png"

	PngImage(2, 2, bottom_up).write(path)

	data = path.read_bytes()
	assert data[:8] == b"\x89PNG\r\n\x1a\n"

	width, height, depth, colour = struct.unpack(">IIBB", data[16:26])
	assert (width, height, depth, colour) == (2, 2, 8, 6)

	start = data.index(b"IDAT") + 4
	(length,) = struct.unpack(">I", data[start - 8 : start - 4])
	rows = zlib.decompress(data[start : start + length])
	assert rows == b"\x00" + blue * 2 + b"\x00" + red * 2


def test_a_png_of_the_wrong_size_is_refused() -> None:
	with pytest.raises(ValueError, match="2x2 RGBA needs 16 bytes, got 12"):
		PngImage(2, 2, bytes(12))
