"""Drawing a snag: strokes projected into the scene, the objects under them, the anchor and the viewpoint."""

import math

import bpy
import pytest

from snagtag.drawing import SnagDrawing
from snagtag.storage import SnagStore
from snagtag.viewport.geometry import ViewGeometry
from snagtag.viewport.placement import SnagPlacement

# The top view sees 7.2 m across its 200 pixels at 10 m: 0.072 m a pixel on the ground
METRES_PER_PIXEL_AT_10 = 0.072


def test_a_stroke_over_a_surface_lies_on_it(plane, top_view) -> None:
	drawing = SnagDrawing(bpy.context.scene)
	drawing.add_stroke(top_view(), [(95.0, 50.0), (100.0, 50.0), (110.0, 50.0)], thickness=4.0)

	snag = drawing.finish()

	assert snag.name == "S1" and snag.thread == []
	assert snag.objects == ["Plane"] and snag.anchor == "Plane"
	assert snag.strokes[0].thickness == 4.0
	assert list(snag.strokes[0].points) == [
		pytest.approx((-5 * METRES_PER_PIXEL_AT_10, 0.0, 0.0), abs=1e-4),
		pytest.approx((0.0, 0.0, 0.0), abs=1e-4),
		pytest.approx((10 * METRES_PER_PIXEL_AT_10, 0.0, 0.0), abs=1e-4),
	]


def test_a_stroke_in_the_air_lies_at_the_depth_of_the_3d_cursor(plane, top_view) -> None:
	bpy.context.scene.cursor.location = (0.0, 0.0, 4.0)

	drawing = SnagDrawing(bpy.context.scene)
	drawing.add_stroke(top_view(), [(10.0, 50.0), (20.0, 50.0)])
	snag = drawing.finish()

	assert snag.objects == [] and snag.anchor is None
	assert snag.strokes[0].points[0] == pytest.approx((-90 * METRES_PER_PIXEL_AT_10 * 0.6, 0.0, 4.0), abs=1e-4)


def test_a_missed_stroke_stays_visible_when_the_3d_cursor_is_behind_the_eye(plane, top_view) -> None:
	bpy.context.scene.cursor.location = (0.0, 0.0, 11.0)
	view = top_view()
	drawing = SnagDrawing(bpy.context.scene)
	drawing.add_stroke(view, [(10.0, 50.0), (20.0, 50.0)])

	point = drawing.strokes[0].points[0]
	assert ViewGeometry(view).pixel(point) == pytest.approx((10.0, 50.0), abs=1e-3)
	assert point.z == pytest.approx(0.0, abs=1e-4)


def test_a_stroke_lies_flat_at_the_depth_of_the_nearest_surface_it_touches(plane, top_view) -> None:
	bpy.context.scene.cursor.location = (0.0, 0.0, 4.0)
	bpy.ops.mesh.primitive_plane_add(size=2.0, location=(3.0, 0.0, -2.0))

	drawing = SnagDrawing(bpy.context.scene)
	drawing.add_stroke(top_view(), [(100.0, 50.0), (120.0, 50.0), (140.0, 50.0), (160.0, 50.0)])
	points = SnagPlacement(drawing.finish()).strokes()[0][0]

	# The near plane is 10 m below the eye: the whole stroke stays there, over the far plane too
	assert [point.z for point in points] == pytest.approx([0.0, 0.0, 0.0, 0.0], abs=1e-4)
	assert points[3].x == pytest.approx(60 * METRES_PER_PIXEL_AT_10, abs=1e-4)


def test_a_ring_around_a_post_keeps_its_badge_at_the_post_not_on_the_floor_behind(plane, top_view) -> None:
	bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 3.0))
	ring = [
		(100.0 + 12.0 * math.cos(turn / 8 * math.tau), 50.0 + 12.0 * math.sin(turn / 8 * math.tau)) for turn in range(8)
	]

	drawing = SnagDrawing(bpy.context.scene)
	drawing.add_stroke(top_view(), ring)
	centre = SnagPlacement(drawing.finish()).centre()

	# The post's top is 3.5 m high; the ring's sides pass over the floor
	assert centre is not None and tuple(centre) == pytest.approx((0.0, 0.0, 3.5), abs=1e-3)


def test_strokes_keep_the_local_coordinates_of_their_anchor(plane, top_view) -> None:
	plane.location = (0.0, 0.0, -2.0)
	plane.scale = (2.0, 2.0, 2.0)
	bpy.context.view_layer.update()

	drawing = SnagDrawing(bpy.context.scene)
	drawing.add_stroke(top_view(), [(100.0, 50.0), (110.0, 50.0)])
	snag = drawing.finish()

	# 12 m below the eye a pixel covers 1.2 times more ground, halved by the plane's scale
	assert snag.strokes[0].points[1] == pytest.approx((10 * METRES_PER_PIXEL_AT_10 * 1.2 / 2, 0.0, 0.0), abs=1e-4)

	plane.location.x = 5.0
	assert SnagStore().load(1).strokes == snag.strokes


def test_the_anchor_is_the_object_most_of_the_drawing_covers(plane, top_view) -> None:
	bpy.ops.mesh.primitive_cube_add(size=1.0, location=(1.5, 0.0, 0.0))
	bpy.context.active_object.name = "Box"

	drawing = SnagDrawing(bpy.context.scene)
	drawing.add_stroke(top_view(), [(100.0, 50.0), (121.0, 50.0)])
	drawing.add_stroke(top_view(), [(119.0, 50.0), (121.0, 51.0), (122.0, 52.0)])
	snag = drawing.finish()

	assert snag.objects == ["Box", "Plane"] and snag.anchor == "Box"
	assert len(snag.strokes) == 2


def test_in_local_view_the_stroke_passes_through_objects_not_isolated(plane, top_view) -> None:
	bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 3.0))
	bpy.context.active_object.name = "Lid"
	isolated = top_view(local_view=("Plane",))

	drawing = SnagDrawing(bpy.context.scene)
	drawing.add_stroke(isolated, [(100.0, 50.0)])
	snag = drawing.finish()

	assert snag.objects == ["Plane"]
	assert snag.strokes[0].points[0] == pytest.approx((0.0, 0.0, 0.0), abs=1e-4)
	assert snag.viewpoint is not None and snag.viewpoint.local_view == ("Plane",)


def test_strokes_from_another_view_add_a_view_to_the_snag(plane, top_view) -> None:
	drawing = SnagDrawing(bpy.context.scene)
	drawing.add_stroke(top_view(), [(100.0, 50.0)])
	drawing.add_stroke(top_view(height=6.0), [(100.0, 50.0), (110.0, 50.0)])
	drawing.add_stroke(top_view(), [(120.0, 50.0)])

	snag = SnagStore().load(drawing.finish().number)

	assert [view.distance for view in snag.views] == [10.0, 6.0]
	assert [stroke.view for stroke in snag.strokes] == [0, 1, 0]
	assert snag.views[0].window_matrix == pytest.approx(top_view().window_matrix)


def test_a_view_left_without_strokes_is_dropped(plane, top_view) -> None:
	drawing = SnagDrawing(bpy.context.scene)
	drawing.add_stroke(top_view(), [(100.0, 50.0)])
	drawing.add_stroke(top_view(height=6.0), [(100.0, 50.0)])
	drawing.add_stroke(top_view(height=4.0), [(100.0, 50.0)])

	drawing.erase(top_view(height=6.0), (100.0, 50.0), radius=6.0)
	snag = drawing.finish()

	assert [view.distance for view in snag.views] == [10.0, 4.0]
	assert [stroke.view for stroke in snag.strokes] == [0, 1]


def test_erasing_spares_the_strokes_of_other_views(plane, top_view) -> None:
	drawing = SnagDrawing(bpy.context.scene)
	drawing.add_stroke(top_view(), [(100.0, 50.0)])
	drawing.add_stroke(top_view(height=6.0), [(100.0, 50.0)])

	drawing.erase(top_view(), (100.0, 50.0), radius=6.0)

	assert [stroke.view for stroke in drawing.strokes] == [1]


def test_a_drawn_snag_survives_saving_and_reopening(plane, top_view, tmp_path) -> None:
	drawing = SnagDrawing(bpy.context.scene)
	drawing.add_stroke(top_view(local_view=("Plane",)), [(100.0, 50.0), (110.0, 50.0)], thickness=2.0)
	snag = drawing.finish()

	path = str(tmp_path / "yard.blend")
	bpy.ops.wm.save_as_mainfile(filepath=path)
	bpy.ops.wm.open_mainfile(filepath=path)

	assert SnagStore().load(1) == snag


def test_erasing_the_middle_of_a_stroke_splits_it(plane, top_view) -> None:
	drawing = SnagDrawing(bpy.context.scene)
	drawing.add_stroke(top_view(), [(80.0, 50.0), (90.0, 50.0), (100.0, 50.0), (110.0, 50.0), (120.0, 50.0)])

	drawing.erase(top_view(), (100.0, 52.0), radius=6.0)

	assert [len(stroke.points) for stroke in drawing.strokes] == [2, 2]
	assert drawing.strokes[1].points[0].x == pytest.approx(10 * METRES_PER_PIXEL_AT_10, abs=1e-4)


def test_erasing_leaves_no_stray_dots_and_spares_strokes_out_of_reach(plane, top_view) -> None:
	drawing = SnagDrawing(bpy.context.scene)
	drawing.add_stroke(top_view(), [(100.0, 50.0), (104.0, 50.0), (130.0, 50.0)])
	drawing.add_stroke(top_view(), [(100.0, 80.0)])

	drawing.erase(top_view(), (102.0, 50.0), radius=6.0)

	assert [len(stroke.points) for stroke in drawing.strokes] == [1]
	assert drawing.strokes[0].points[0].y == pytest.approx(30 * METRES_PER_PIXEL_AT_10, abs=1e-4)
