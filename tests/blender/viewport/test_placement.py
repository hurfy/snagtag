"""Cached world geometry shared by the badge, occlusion test and label gizmo."""

from dataclasses import replace
from weakref import ref

from snagtag.core import Snag, Stroke
from snagtag.viewport.placement import SnagPlacement


def test_samples_cross_stroke_boundaries_and_keep_the_endpoints() -> None:
	snag = Snag(
		1,
		"Scene",
		strokes=[
			Stroke(((0, 0, 0), (1, 0, 0)), 3),
			Stroke(((20, 0, 0),), 3, 1),
			Stroke(((2, 0, 0), (3, 0, 0), (4, 0, 0)), 3),
		],
	)
	world = SnagPlacement(snag)

	assert [v.x for v in world.samples(3)] == [0, 2, 4]
	assert [v.x for v in world.samples(8)] == list(range(5))
	assert world.centre().x == 2
	assert world.centre() is SnagPlacement(snag).centre()


def test_label_corner_tracks_both_the_selected_view_and_region_size(top_view) -> None:
	snag = Snag(2, "Scene", strokes=[Stroke(((0, 0, 0),), 2), Stroke(((1, 1, 0),), 2, 1)])
	view = top_view()
	world = SnagPlacement(snag)

	assert world.corner(view, 0) == (100, 50)
	assert world.corner(view, 1)[0] > 100
	assert world.corner(replace(view, size=(400, 200)), 0) == (200, 100)


def test_geometry_cache_does_not_keep_dead_snapshots_alive() -> None:
	snag = Snag(3, "Scene")
	number = id(snag)
	weak = ref(snag)
	SnagPlacement(snag).strokes()

	assert number in SnagPlacement._kept

	del snag
	assert weak() is None
	assert number not in SnagPlacement._kept
