"""Regression cases for chat geometry, editing and repeated viewport updates."""

from itertools import combinations
from types import SimpleNamespace

import pytest
from mathutils import Vector

from snagtag.chat import ChatSession, ChatWindow, SNAGTAG_OT_chat, TextWrap
from snagtag.core import Author, ChatDraft, Entry, Snag, SnagError, Status
from snagtag.storage import SnagStore


@pytest.mark.parametrize(
	"size, scale, sidebar",
	[
		((1200, 800), 1.0, 300),
		((300, 445), 1.0, 0),
		((550, 490), 1.35, 160),
		((420, 320), 2.0, 200),
		((220, 190), 1.5, 0),
	],
)
def test_header_buttons_do_not_collide_or_leave_the_window(size, scale, sidebar, top_view) -> None:
	for status in Status:
		for views in (1, 3, 111):
			snag = Snag(12765, "Scene", status=status, views=[top_view()] * views)
			draft = ChatDraft()
			draft.type("multiple lines\n" * 8)
			window = ChatWindow(snag, draft, scale, size, right=sidebar, view=views - 1, notice="Unable to send")

			assert window._title == "#12765"
			assert window._status.lower() == status.value

			first_button = min(b.low.x for b in window.buttons if b.name != "send")
			assert (
				window._status_x + TextWrap.width(window._status, 11.5 * window.scale) + 28 * window.scale
				< first_button
			)
			assert 0 <= window.low.x < window.high.x <= size[0] - sidebar
			assert 0 <= window.low.y < window.high.y <= size[1]

			for button in window.buttons:
				assert window.holds(button.low) and window.holds(button.high)
				assert window.button_at(button.centre) is button

			for a, b in combinations(window.buttons, 2):
				assert a.high.x <= b.low.x or a.high.y <= b.low.y or a.low.x >= b.high.x or a.low.y >= b.high.y


def test_send_stays_in_the_same_place_with_an_empty_or_multiline_draft() -> None:
	snag = Snag(25, "Scene")
	empty = ChatWindow(snag, ChatDraft(), 1, (1000, 900))
	draft = ChatDraft("line\n" * 20, 100)
	full = ChatWindow(snag, draft, 1, (1000, 900))
	send = next(button for button in empty.buttons if button.name == "send")

	assert send.half.x > 2 * send.half.y
	assert full.button_at(send.centre) == send
	assert full._field_low.x + 12 + full._field_room < send.low.x
	assert full._field_low.y < send.low.y < send.high.y < full._field_high.y


def test_chat_uses_space_under_its_own_tab_and_avoids_other_sidebar_controls() -> None:
	tab = SimpleNamespace(type="UI", alignment="RIGHT", width=280, height=850, y=75, active_panel_category="Snagtag")
	context = SimpleNamespace(
		area=SimpleNamespace(regions=[tab]),
		preferences=SimpleNamespace(system=SimpleNamespace(use_region_overlap=True)),
	)
	operator = SimpleNamespace(_region=SimpleNamespace(y=75))
	right, limit = SNAGTAG_OT_chat._sidebar(operator, context, 1)
	snag = Snag(25, "Scene", thread=[Entry(Author.AGENT, "2026-12-19 12:00", "Line")] * 40)
	window = ChatWindow(snag, ChatDraft(), 1, (1155, 908), right=right, max_height=limit)

	assert window.high.x == 1155 - 16
	assert window.high.y < tab.height - 360
	assert window.thread < window.content

	tab.active_panel_category = "Item"
	assert SNAGTAG_OT_chat._sidebar(operator, context, 1) == (280, None)

	tab.active_panel_category = "Snagtag"
	tab.height = 400

	assert SNAGTAG_OT_chat._sidebar(operator, context, 1) == (280, None)

	context.preferences.system.use_region_overlap = False
	assert SNAGTAG_OT_chat._sidebar(operator, context, 1) == (0, None)


def test_click_and_vertical_arrows_use_the_visible_line_and_keep_the_column() -> None:
	draft = ChatDraft("floor\nfloor", 8)
	window = ChatWindow(Snag(4, "Scene"), draft, 1, (800, 600))
	send = next(button for button in window.buttons if button.name == "send")

	assert window.caret_at(send.centre) is None
	assert window.caret_at(window.high) is None
	assert window.caret_at(Vector((window.left + 12, send.centre.y))) == 6
	assert window.vertical(-1) == 2

	draft.caret = 2
	assert window.vertical(1) == 8


def test_a_long_paste_keeps_every_character_and_offset() -> None:
	text = "Тест_123" * 600 + "\n\nend"
	lines = TextWrap.lines(text, 13, 137)

	assert "".join(line for _, line in lines) == text.replace("\n", "")
	assert all(text.startswith(line, start) for start, line in lines)
	assert all(TextWrap.width(line, 13) <= 137 for _, line in lines)
	assert lines[-1] == (len(text) - 3, "end")


def test_a_chat_reuses_a_read_only_snapshot_until_the_thread_changes(make_snag) -> None:
	make_snag("Gap")
	session = ChatSession(1)
	first = session.snag

	assert session.snag is first

	session.draft.type("Here")
	assert session.send()
	assert session.snag is not first
	assert [entry.text for entry in first.thread] == ["Gap"]
	assert session.snag.thread[-1].text == "Here"

	SnagStore().delete(1)

	with pytest.raises(SnagError):
		_ = session.snag


def test_measured_history_is_reused_while_typing_and_scrolling() -> None:
	snag = Snag(1, "Scene", thread=[Entry(Author.AGENT, "2026-12-19 12:00", f"Line {i}") for i in range(50)])
	first = ChatWindow(snag, ChatDraft(), 1, (800, 600))
	next_window = ChatWindow(snag, ChatDraft("Hello", 5), 1, (800, 600), scroll=60)

	assert first._history is next_window._history
	assert next_window.scroll == 60

	snag.change(Author.USER, Entry.now(), message="Thanks")
	assert ChatWindow(snag, ChatDraft(), 1, (800, 600)).content > first.content
