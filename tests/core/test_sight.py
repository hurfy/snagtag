"""What the viewport shows of each snag: its drawing at its viewpoint, a badge anywhere else."""

from dataclasses import replace

import pytest

from snagtag.core import Fade, Perspective, Snag, SnagSight, Status, Stroke, Viewpoint

IDENTITY = (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0)

FRONT = Viewpoint(
	perspective=Perspective.PERSP,
	location=(0.0, 0.0, 0.0),
	rotation=(1.0, 0.0, 0.0, 0.0),
	distance=10.0,
	lens=50.0,
	view_matrix=IDENTITY,
	window_matrix=IDENTITY,
	size=(800, 600),
)

SIDE = replace(FRONT, location=(5.0, 0.0, 0.0))

DOT = Stroke(((0.0, 0.0, 0.0),), 3.0)


def drawn_snag(
	status: Status = Status.OPEN, objects: tuple[str, ...] = ("Wall",), viewpoint: Viewpoint = FRONT
) -> Snag:
	return Snag(1, "Gap", "Scene", list(objects), status, viewpoint=viewpoint, strokes=[DOT])


def test_at_its_viewpoint_a_snag_shows_its_drawing_and_no_badge() -> None:
	sight = SnagSight(FRONT)

	assert sight.drawing(drawn_snag())
	assert not sight.badge(drawn_snag())


def test_away_from_its_viewpoint_a_snag_shows_a_badge_instead() -> None:
	sight = SnagSight(SIDE)

	assert not sight.drawing(drawn_snag())
	assert sight.badge(drawn_snag())


@pytest.mark.parametrize("view", [FRONT, SIDE])
def test_a_closed_snag_shows_nothing(view: Viewpoint) -> None:
	sight = SnagSight(view)
	closed = drawn_snag(Status.CLOSED)

	assert not sight.drawing(closed)
	assert not sight.badge(closed)


def test_a_snag_made_without_drawing_has_no_badge() -> None:
	assert not SnagSight(SIDE).badge(Snag(1, "Gap", "Scene", ["Wall"]))


def test_in_local_view_only_the_snags_of_the_shown_objects_have_badges() -> None:
	sight = SnagSight(replace(SIDE, local_view=("Wall", "Door")))

	assert sight.badge(drawn_snag(objects=("Roof", "Door")))
	assert not sight.badge(drawn_snag(objects=("Roof",)))


def test_in_local_view_a_snag_over_empty_space_goes_by_the_objects_isolated_when_it_was_drawn() -> None:
	isolated = replace(FRONT, local_view=("Wall",))
	sight = SnagSight(replace(SIDE, local_view=("Wall",)))

	assert sight.badge(drawn_snag(objects=(), viewpoint=isolated))
	assert not sight.badge(drawn_snag(objects=()))


def test_a_drawing_fades_in_when_the_view_arrives_and_out_when_it_leaves() -> None:
	fade = Fade(seconds=0.4)

	assert fade.level("S1", True, now=10.0) == 0.0
	assert fade.level("S1", True, now=10.2) == pytest.approx(0.5)
	assert fade.level("S1", True, now=11.0) == 1.0
	assert fade.level("S1", False, now=11.1) == pytest.approx(0.75)
	assert fade.level("S1", False, now=12.0) == 0.0


def test_each_drawing_fades_on_its_own() -> None:
	fade = Fade(seconds=0.4)
	fade.level("S1", True, now=0.0)
	fade.level("S1", True, now=1.0)

	assert fade.level("S2", True, now=1.0) == 0.0
	assert fade.level("S1", True, now=1.0) == 1.0
