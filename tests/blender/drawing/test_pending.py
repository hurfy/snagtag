"""The snag being drawn: strokes from any number of views make one snag until it is kept or dropped."""

from collections.abc import Iterator
from types import SimpleNamespace

import bpy
import pytest
from mathutils import Vector

from snagtag.chat import ChatSession, ChatWindow, SNAGTAG_OT_chat
from snagtag.core import ChatDraft, Snag, Viewpoint
from snagtag.drawing.operators import SNAGTAG_OT_draw
from snagtag.drawing.pending import PendingSnag
from snagtag.storage import SnagStore
from snagtag.viewport.press import ViewportPress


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


def test_sending_a_message_keeps_each_pair_of_views_with_its_own_ticket(plane, top_view) -> None:
	for heights, message in [((10.0, 6.0), "Door"), ((8.0, 4.0), "Window")]:
		for height in heights:
			stroke(top_view(height=height))

		snag = PendingSnag.keep()
		assert snag is not None

		chat = ChatSession(snag.number)
		chat.draft.text = message
		assert chat.send()
		assert not PendingSnag.active()

	first, second = SnagStore().snags(bpy.context.scene)

	assert [view.distance for view in first.views] == [10.0, 6.0]
	assert [view.distance for view in second.views] == [8.0, 4.0]
	assert [first.thread[0].text, second.thread[0].text] == ["Door", "Window"]

	for ticket in (first, second):
		assert [line.view for line in ticket.strokes] == [0, 1]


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


def test_unfinished_strokes_only_show_at_the_view_where_they_were_drawn(plane, top_view) -> None:
	first, second = top_view(), top_view(height=6.0)

	stroke(first)
	stroke(second)
	drawing = PendingSnag._drawing

	assert drawing is not None
	assert len(drawing.visible(first)) == 1
	assert len(drawing.visible(second)) == 1
	assert drawing.visible(top_view(height=20.0)) == []
	assert drawing.visible(first) is drawing.visible(first)

	PendingSnag.undo_stroke()

	assert drawing.visible(second) == []
	assert len(drawing.visible(first)) == 1


def test_click_to_dismiss_chat_does_not_start_the_next_ticket() -> None:
	window = ChatWindow(Snag(25, "Scene"), ChatDraft(), 1, (1000, 800))
	region = SimpleNamespace(as_pointer=lambda: 42, x=0, y=0, tag_redraw=lambda: None)
	chat = SimpleNamespace(_region=region, _close=lambda: None)
	event = SimpleNamespace(type="LEFTMOUSE", value="PRESS", mouse_x=440, mouse_y=400)

	assert "PASS_THROUGH" in SNAGTAG_OT_chat._click(chat, bpy.context, event, window, Vector((440, 400)))
	assert ViewportPress.take_dismissal(region, event)
	assert not ViewportPress.take_dismissal(region, event)

	brush = SimpleNamespace(
		_dismiss_at=(440, 400),
		_MOVES=SNAGTAG_OT_draw._MOVES,
		_pixel=lambda e: (e.mouse_x, e.mouse_y),
		_end=lambda: None,
	)
	event.type, event.mouse_x = "MOUSEMOVE", 442
	assert SNAGTAG_OT_draw.modal(brush, None, event) == {"RUNNING_MODAL"}

	event.type, event.value = "LEFTMOUSE", "RELEASE"
	assert SNAGTAG_OT_draw.modal(brush, None, event) == {"CANCELLED"}
	assert not PendingSnag.active()
