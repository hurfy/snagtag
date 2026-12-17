"""The snag being drawn: the strokes from one view make one snag, kept untitled once the view moves away."""

from collections.abc import Iterator

import bpy
import pytest

from snagtag.core import Viewpoint
from snagtag.drawing.pending import PendingSnag
from snagtag.storage import SnagStore

# The viewport the strokes come from, as a region pointer; the tests never draw in it
REGION = 1


@pytest.fixture(autouse=True)
def nothing_pending() -> Iterator[None]:
	yield
	PendingSnag.drop()


def stroke(view: Viewpoint) -> None:
	PendingSnag.add_stroke(bpy.context.scene, REGION, view, [(95.0, 50.0), (110.0, 50.0)], 4.0)


def test_strokes_from_one_view_make_one_untitled_snag(plane, top_view) -> None:
	stroke(top_view())
	stroke(top_view())

	snag = PendingSnag.keep()

	assert snag is not None and (snag.title, len(snag.strokes)) == ("", 2)
	assert not PendingSnag.active()


def test_a_stroke_from_another_view_keeps_the_snag_with_its_view_and_starts_the_next(plane, top_view) -> None:
	stroke(top_view(height=10.0))
	stroke(top_view(height=10.0))
	stroke(top_view(height=6.0))

	kept = SnagStore().load(1)
	following = PendingSnag.keep()

	assert kept.viewpoint is not None
	assert (kept.title, len(kept.strokes), kept.viewpoint.distance) == ("", 2, 10.0)
	assert following is not None and following.viewpoint is not None
	assert (following.number, len(following.strokes), following.viewpoint.distance) == (2, 1, 6.0)


def test_the_snag_keeps_the_view_of_its_first_stroke(plane, top_view) -> None:
	stroke(top_view(height=10.0))
	stroke(top_view(height=10.000001))

	snag = PendingSnag.keep()

	assert snag is not None and snag.viewpoint is not None
	assert (len(snag.strokes), snag.viewpoint.distance) == (2, 10.0)


def test_only_its_own_viewport_looking_elsewhere_moves_the_view_away(plane, top_view) -> None:
	stroke(top_view())

	assert not PendingSnag.moved(REGION, top_view())
	assert PendingSnag.moved(REGION, top_view(height=6.0))
	assert not PendingSnag.moved(REGION + 1, top_view(height=6.0))
