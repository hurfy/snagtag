"""A drag of the cursor turned into stroke points the way Annotate does it, without Blender."""

import pytest

from snagtag.core import HandStroke


def stroke(smoothing: float, *pixels: tuple[float, float], steady: bool = False) -> list[tuple[float, float]]:
	hand = HandStroke(smoothing)

	for pixel in pixels:
		hand.move(pixel, steady=steady)

	return hand.points


def test_the_cursor_shaking_within_two_pixels_adds_no_points() -> None:
	assert stroke(0.0, (0.0, 0.0), (1.0, 1.0), (2.0, 0.0), (2.0, 2.0)) == [(0.0, 0.0), (2.0, 2.0)]


def test_without_smoothing_the_points_are_where_the_cursor_was() -> None:
	assert stroke(0.0, (0.0, 0.0), (3.0, 0.0), (6.0, 9.0)) == [(0.0, 0.0), (3.0, 0.0), (6.0, 9.0)]


def test_a_new_point_pulls_the_one_before_last_halfway_to_the_average_of_its_neighbours() -> None:
	assert stroke(0.5, (0.0, 0.0), (3.0, 0.0), (6.0, 9.0)) == [(0.0, 0.0), (3.0, 1.5), (6.0, 9.0)]


def test_a_new_point_smooths_the_two_before_last_less_and_less() -> None:
	points = stroke(0.5, (0.0, 0.0), (3.0, 0.0), (6.0, 9.0), (9.0, 0.0))

	assert points == [(0.0, 0.0), pytest.approx((2.916667, 1.8125)), (5.25, 5.8125), (9.0, 0.0)]


def test_a_steady_hand_waits_for_the_cursor_to_leave_the_radius_and_follows_it_a_quarter_of_the_way() -> None:
	hand = HandStroke(0.5)
	hand.move((0.0, 0.0))
	hand.move((20.0, 0.0), steady=True)
	hand.move((100.0, 0.0), steady=True)

	assert hand.points == [(0.0, 0.0), (25.0, 0.0)]
