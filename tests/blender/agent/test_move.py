"""Snags whose object is gone, and the agent moving a snag when the scene changed under it."""

import bpy
import pytest

import snagtag
from snagtag.core import SnagError
from snagtag.drawing import SnagDrawing


@pytest.fixture
def gap(plane, top_view) -> str:
	"""S1, two points drawn on the plane lowered to 2 m below the origin."""

	plane.location = (0.0, 0.0, -2.0)
	bpy.context.view_layer.update()
	drawing = SnagDrawing(bpy.context.scene)
	drawing.add_stroke(top_view(), [(100.0, 50.0), (110.0, 50.0)], thickness=4.0)
	return drawing.finish(top_view(), "Gap").name


def strokes(snag: str) -> str:
	return snagtag.get(snag, detail=True).splitlines()[4]


def test_a_snag_of_a_deleted_object_stays_where_the_object_was_and_is_marked(gap, plane) -> None:
	bpy.ops.object.select_all(action="DESELECT")
	plane.select_set(True)
	bpy.ops.object.delete()

	assert snagtag.find().splitlines()[1] == 'S1 open "Gap" | Plane | 0 entries | orphan'
	assert snagtag.get(gap).splitlines()[0].endswith("| orphan: Plane is gone; update(move_to=...) moves the snag")
	assert strokes(gap) == "  1: 2 points, 4 px, from (0, 0, -2) to (0.864, 0, -2)"


def test_a_snag_of_an_object_removed_from_the_file_stays_where_the_object_was(gap, plane) -> None:
	bpy.data.objects.remove(plane)

	assert snagtag.find().splitlines()[1].endswith("| orphan")
	assert strokes(gap) == "  1: 2 points, 4 px, from (0, 0, -2) to (0.864, 0, -2)"


def test_a_snag_stays_where_its_object_was_moved_before_it_was_removed(gap, plane) -> None:
	plane.location.x = 3.0
	bpy.context.view_layer.update()
	bpy.data.objects.remove(plane)

	assert strokes(gap) == "  1: 2 points, 4 px, from (3, 0, -2) to (3.864, 0, -2)"


def test_moving_a_snag_to_an_object_anchors_it_there_without_moving_the_drawing(gap, plane) -> None:
	bpy.data.objects.remove(plane)
	bpy.ops.mesh.primitive_cube_add(location=(5.0, 0.0, 0.0))
	bpy.context.active_object.name = "Wall"

	answer = snagtag.update(gap, move_to="Wall")

	assert answer == "S1 is anchored to Wall; it stays open; the thread has 0 entries"
	assert snagtag.find().splitlines()[1] == 'S1 open "Gap" | Wall | 0 entries'
	assert strokes(gap) == "  1: 2 points, 4 px, from (0, 0, -2) to (0.864, 0, -2)"

	bpy.data.objects["Wall"].location.z += 1.0
	bpy.context.view_layer.update()

	assert strokes(gap) == "  1: 2 points, 4 px, from (0, 0, -1) to (0.864, 0, -1)"


def test_moving_a_snag_to_a_point_carries_the_drawing_and_its_viewpoint_there(gap) -> None:
	answer = snagtag.update(gap, status="wip", message="Moved", move_to=(0.432, 0.0, 1.0))

	assert answer == "S1 is moved to (0.432, 0, 1); it is wip; the thread has 1 entry"
	assert strokes(gap) == "  1: 2 points, 4 px, from (0, 0, 1) to (0.864, 0, 1)"
	assert (
		snagtag
		.get(gap, detail=True)
		.splitlines()[1]
		.startswith("viewpoint: persp, eye (0, 0, 13) looking at (0, 0, 3)")
	)


def test_the_agent_cannot_move_a_closed_snag(gap) -> None:
	snag = bpy.context.scene.snagtag.snags[0]
	snag.status = "closed"

	with pytest.raises(SnagError, match="S1 is closed"):
		snagtag.update(gap, move_to=(0.0, 0.0, 0.0))


def test_a_snag_made_without_drawing_cannot_move(make_snag) -> None:
	make_snag("Gap")

	with pytest.raises(SnagError, match="S1 has no drawing to move"):
		snagtag.update("S1", move_to=(0.0, 0.0, 0.0))


def test_moving_to_an_unknown_object_says_how_to_name_the_target(gap) -> None:
	with pytest.raises(SnagError, match="No object 'Wal' in scene 'Scene': move_to takes an object name or"):
		snagtag.update(gap, move_to="Wal")
