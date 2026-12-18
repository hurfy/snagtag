"""The snag being drawn: strokes from any number of views make one snag until it is kept or dropped."""

from collections.abc import Iterator

import bpy
import pytest

from snagtag.core import Viewpoint
from snagtag.drawing.pending import PendingSnag
from snagtag.storage import SnagStore


@pytest.fixture(autouse=True)
def nothing_pending() -> Iterator[None]:
	yield
	PendingSnag.drop()


def stroke(view: Viewpoint) -> None:
	PendingSnag.add_stroke(bpy.context.scene, view, [(95.0, 50.0), (110.0, 50.0)], 4.0)


def test_strokes_from_one_view_make_one_snag_without_messages(plane, top_view) -> None:
	stroke(top_view())
	stroke(top_view())

	snag = PendingSnag.keep()

	assert snag is not None and (snag.thread, len(snag.strokes)) == ([], 2)
	assert not PendingSnag.active()


def test_a_stroke_from_another_view_joins_the_same_snag_as_its_second_view(plane, top_view) -> None:
	stroke(top_view(height=10.0))
	stroke(top_view(height=10.0))
	stroke(top_view(height=6.0))

	assert SnagStore().snags(bpy.context.scene) == []

	snag = PendingSnag.keep()

	assert snag is not None and snag.number == 1
	assert [view.distance for view in snag.views] == [10.0, 6.0]
	assert [stroke.view for stroke in snag.strokes] == [0, 0, 1]


def test_the_snag_keeps_the_view_of_its_first_stroke(plane, top_view) -> None:
	stroke(top_view(height=10.0))
	stroke(top_view(height=10.000001))

	snag = PendingSnag.keep()

	assert snag is not None and snag.viewpoint is not None
	assert (len(snag.strokes), snag.viewpoint.distance) == (2, 10.0)


def test_dropping_keeps_no_snag(plane, top_view) -> None:
	stroke(top_view())
	stroke(top_view(height=6.0))

	PendingSnag.drop()

	assert SnagStore().snags(bpy.context.scene) == []
	assert not PendingSnag.active()
