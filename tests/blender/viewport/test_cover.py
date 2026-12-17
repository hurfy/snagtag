"""A drawing the scene hides from a view: its badge would only crowd the viewport."""

import bpy

from snagtag.core import Snag, Viewpoint
from snagtag.drawing import SnagDrawing
from snagtag.viewport.cover import SnagCover


def _gap(top_view) -> Snag:
	"""A short line across the middle of the plane: from 0.72 m left of the origin to 0.72 m right of it."""

	drawing = SnagDrawing(bpy.context.scene)
	drawing.add_stroke(top_view(), [(90.0, 50.0), (100.0, 50.0), (110.0, 50.0)])
	return drawing.finish(top_view(), "Gap")


def _board(size: float, x: float, height: float = 2.0) -> bpy.types.Object:
	bpy.ops.mesh.primitive_plane_add(size=size, location=(x, 0.0, height))
	board: bpy.types.Object = bpy.context.active_object
	return board


def _covered(snag: Snag, view: Viewpoint) -> bool:
	return SnagCover(bpy.context.scene, bpy.context.evaluated_depsgraph_get(), view).covered(snag)


def test_a_drawing_in_sight_is_not_covered(plane, top_view) -> None:
	snag = _gap(top_view)

	assert not _covered(snag, top_view(height=20.0))


def test_a_drawing_under_another_surface_is_covered(plane, top_view) -> None:
	snag = _gap(top_view)
	_board(size=4.0, x=0.0)

	assert _covered(snag, top_view())


def test_a_drawing_shows_while_part_of_it_is_in_sight(plane, top_view) -> None:
	snag = _gap(top_view)
	# Over the left end of the line only
	_board(size=1.0, x=-0.6)

	assert not _covered(snag, top_view())


def test_objects_the_view_does_not_show_as_surfaces_do_not_cover(plane, top_view) -> None:
	snag = _gap(top_view)
	board = _board(size=4.0, x=0.0)

	assert not _covered(snag, top_view(local_view=("Plane",)))

	board.display_type = "WIRE"
	assert not _covered(snag, top_view())

	board.display_type = "SOLID"
	board.hide_set(True)
	assert not _covered(snag, top_view())
