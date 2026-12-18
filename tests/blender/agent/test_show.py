"""``show()``: the snag's viewpoint drawn off screen with its strokes, saved as a PNG beside the .blend."""

from pathlib import Path

import bpy
import pytest

import snagtag
from snagtag.core import Author, Entry, SnagError, Status
from snagtag.drawing import SnagDrawing
from snagtag.storage import SnagStore
from snagtag.viewport.palette import StatusPalette


class Shot:
	"""A PNG shot read back through Blender: pixels bottom row first, 0..1 a channel."""

	def __init__(self, path: str) -> None:
		image = bpy.data.images.load(path)
		self.size = tuple(image.size)
		self._pixels = list(image.pixels)
		bpy.data.images.remove(image)

	def at(self, x: int, y: int) -> tuple[float, ...]:
		start = (y * self.size[0] + x) * 4
		return tuple(self._pixels[start : start + 4])


def draw(view, message: str = "", pixels=((95.0, 50.0), (110.0, 50.0))) -> str:
	drawing = SnagDrawing(bpy.context.scene)
	drawing.add_stroke(view, list(pixels), thickness=4.0)
	snag = drawing.finish()

	if message:
		snag.change(Author.USER, Entry.now(), None, message)
		SnagStore().save(snag)

	return snag.name


def save(tmp_path: Path) -> Path:
	path = tmp_path / "yard.blend"
	bpy.ops.wm.save_as_mainfile(filepath=str(path))
	return path


def test_show_refuses_an_unsaved_file_and_asks_to_save(plane, top_view) -> None:
	draw(top_view())

	with pytest.raises(SnagError, match="Save the .blend first"):
		snagtag.show("S1")


def test_show_writes_the_shot_beside_the_blend_with_the_strokes_in_the_status_colour(plane, top_view, tmp_path) -> None:
	draw(top_view(), "Gap")
	save(tmp_path)

	path = snagtag.show("S1")

	assert Path(path) == tmp_path / "yard.snags" / "shots" / "S1.png"
	shot = Shot(path)
	assert shot.size == (200, 100)
	assert shot.at(100, 50) == pytest.approx(StatusPalette.colour(Status.OPEN), abs=2 / 255)
	assert shot.at(100, 90) != pytest.approx(StatusPalette.colour(Status.OPEN), abs=2 / 255)


def test_an_orbit_turns_the_view_around_the_centre_of_the_drawing(plane, top_view, tmp_path) -> None:
	draw(top_view())
	save(tmp_path)
	blue = pytest.approx(StatusPalette.colour(Status.OPEN), abs=2 / 255)

	straight, turned = Shot(snagtag.show("S1")), Shot(snagtag.show("S1", orbit=90.0))

	# The stroke runs 15 pixels across the top view, centred on pixel (102.5, 50); a quarter turn stands it up
	assert Path(snagtag.show("S1", orbit=90.0)).name == "S1-orbit90.png"
	assert straight.at(108, 50) == blue and turned.at(108, 50) != blue
	assert turned.at(102, 56) == blue and straight.at(102, 56) != blue


def test_a_local_view_shot_shows_only_the_isolated_objects(plane, top_view, tmp_path) -> None:
	bpy.ops.mesh.primitive_plane_add(size=100.0, location=(0.0, 0.0, 5.0))
	lid = bpy.context.active_object
	lid.name = "Lid"

	draw(top_view(local_view=("Plane",)))
	draw(top_view())
	save(tmp_path)

	isolated, whole = Shot(snagtag.show("S1")), Shot(snagtag.show("S2"))

	assert isolated.at(5, 5) != pytest.approx(whole.at(5, 5), abs=2 / 255)
	assert not lid.hide_get()


def test_a_snag_made_without_drawing_has_nothing_to_show(make_snag, tmp_path) -> None:
	make_snag("Gap")
	save(tmp_path)

	with pytest.raises(SnagError, match="S1 has no drawing to show"):
		snagtag.show("S1")


def test_a_snag_drawn_from_two_views_has_a_shot_for_each_with_its_own_strokes(plane, top_view, tmp_path) -> None:
	drawing = SnagDrawing(bpy.context.scene)
	drawing.add_stroke(top_view(), [(95.0, 50.0), (110.0, 50.0)], thickness=4.0)
	drawing.add_stroke(top_view(height=6.0), [(95.0, 80.0), (110.0, 80.0)], thickness=4.0)
	drawing.finish()
	save(tmp_path)
	blue = pytest.approx(StatusPalette.colour(Status.OPEN), abs=2 / 255)

	first, second = Shot(snagtag.show("S1")), Shot(snagtag.show("S1", view=2))

	assert Path(snagtag.show("S1", view=2)).name == "S1-view2.png"
	assert first.at(100, 50) == blue and first.at(100, 80) != blue
	assert second.at(100, 80) == blue and second.at(100, 50) != blue

	with pytest.raises(SnagError, match="S1 has 2 views: pass view= from 1 to 2"):
		snagtag.show("S1", view=3)
