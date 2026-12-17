"""The smooth move of the view to a snag's viewpoint."""

import math

import pytest

from snagtag.core import ViewPose, ViewTween

HALF = math.sqrt(0.5)

START = ViewPose(location=(0.0, 0.0, 0.0), rotation=(1.0, 0.0, 0.0, 0.0), distance=2.0, lens=50.0)
END = ViewPose(location=(4.0, 2.0, 0.0), rotation=(0.0, 0.0, 0.0, 1.0), distance=8.0, lens=30.0)


def test_the_move_starts_at_the_start_and_ends_exactly_at_the_end() -> None:
	tween = ViewTween(START, END)

	assert tween.at(0.0) == START
	assert tween.at(1.0) == END
	assert tween.at(1.5) == END


def test_halfway_the_view_is_in_the_middle_of_the_way() -> None:
	middle = ViewTween(START, END).at(0.5)

	assert middle.location == pytest.approx((2.0, 1.0, 0.0))
	assert middle.lens == pytest.approx(40.0)
	# Zooming feels even when the distance changes by the same factor each moment
	assert middle.distance == pytest.approx(4.0)
	# Half of a 180 degree turn about Z
	assert middle.rotation == pytest.approx((HALF, 0.0, 0.0, HALF))


def test_the_view_turns_the_short_way_round() -> None:
	end = ViewPose(location=(0.0, 0.0, 0.0), rotation=(-HALF, 0.0, 0.0, -HALF), distance=2.0, lens=50.0)

	middle = ViewTween(START, end).at(0.5)

	# The end is a 90 degree turn written with the other sign: halfway is 45 degrees, not 135
	assert abs(middle.rotation[0]) == pytest.approx(math.cos(math.radians(22.5)))


def test_the_move_eases_in_and_out() -> None:
	tween = ViewTween(START, END)

	assert tween.at(0.1).location[0] < 0.4
	assert tween.at(0.9).location[0] > 3.6
