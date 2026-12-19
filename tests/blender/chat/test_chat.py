"""A snag's chat over the viewport: the keys that write and send, its answers and how its window is laid out."""

from dataclasses import replace
from types import SimpleNamespace

import bpy
import pytest
from mathutils import Vector

import snagtag
from snagtag.chat import ChatKey, ChatSession, ChatWindow, KeyPress, SNAGTAG_OT_chat, TextWrap
from snagtag.core import Author, ChatDraft, Snag, Status
from snagtag.storage import SnagStore
from snagtag.viewport.press import ViewportPress

REGION = (1200, 800)


@pytest.fixture(autouse=True)
def no_drafts() -> None:
	ChatSession.forget()


def typed(session: ChatSession, text: str) -> None:
	for letter in text:
		session.press(KeyPress(letter.upper(), letter))


def last_entry(name: str) -> str:
	return snagtag.get(name).splitlines()[-1]


def test_letters_go_into_the_draft_and_shift_enter_breaks_the_line(make_snag) -> None:
	make_snag()
	session = ChatSession(1)

	typed(session, "Gap")
	session.press(KeyPress("RET", "\r", shift=True))
	typed(session, "here")

	assert session.draft.text == "Gap\nhere"


def test_chat_and_panel_send_without_reading_stroke_points(make_snag, monkeypatch) -> None:
	make_snag("Door")
	chat = ChatSession(1)
	panel = bpy.context.scene.snagtag_panel

	def reject_drawing(data):
		raise AssertionError("A reply should only need the thread")

	with monkeypatch.context() as patch:
		patch.setattr("snagtag.storage.store.read_strokes", reject_drawing)
		chat.draft.text = "  Move it  "
		assert chat.send()

		panel.draft = "To the left"
		assert not panel.draft

	assert [entry.text for entry in chat.snag.thread] == ["Door", "Move it", "To the left"]


def test_enter_sends_and_escape_dismisses(make_snag) -> None:
	make_snag()
	session = ChatSession(1)

	assert session.press(KeyPress("RET", "\r")) is ChatKey.SEND
	assert session.press(KeyPress("NUMPAD_ENTER")) is ChatKey.SEND
	assert session.press(KeyPress("ESC")) is ChatKey.DISMISS


@pytest.mark.parametrize(("button", "action"), [("LEFTMOUSE", "jump"), ("RIGHTMOUSE", "chat")])
def test_one_click_on_a_badge_works_while_another_chat_is_open(monkeypatch, button, action) -> None:
	calls = []
	region = SimpleNamespace(as_pointer=lambda: 42, width=1200, height=800)
	context = SimpleNamespace(region=region)
	chat = SimpleNamespace(_region=region, _close=lambda: calls.append("dismiss"))
	window = ChatWindow(Snag(26, "Scene"), ChatDraft(), 1, REGION)
	event = SimpleNamespace(
		type=button, value="PRESS", mouse_x=440, mouse_y=400, shift=False, ctrl=False, alt=False, oskey=False
	)

	target = Snag(25, "Scene")
	viewport = SimpleNamespace(ready=True, badge_at=lambda pixel: target)
	monkeypatch.setattr("snagtag.viewport.press.ViewportSnags", lambda context: viewport)
	ops = SimpleNamespace(
		jump=lambda mode, snag, view: calls.append(("jump", snag, view)),
		chat=lambda mode, snag: calls.append(("chat", snag, 0)),
	)
	monkeypatch.setattr("snagtag.viewport.press.bpy", SimpleNamespace(ops=SimpleNamespace(snagtag=ops), app=bpy.app))

	result = SNAGTAG_OT_chat._click(chat, context, event, window, Vector((440, 400)))

	assert result == {"FINISHED"}
	assert calls == ["dismiss", (action, 25, 0)]
	assert not ViewportPress.take_dismissal(region, event)


def test_shortcuts_go_to_blender_but_altgr_letters_are_typed(make_snag) -> None:
	make_snag()
	session = ChatSession(1)

	assert session.press(KeyPress("S", "s", ctrl=True)) is ChatKey.IGNORED
	assert session.press(KeyPress("F12")) is ChatKey.IGNORED
	assert session.press(KeyPress("E", "€", ctrl=True, alt=True)) is ChatKey.TYPED
	assert session.draft.text == "€"


def test_ctrl_v_pastes_and_ctrl_backspace_takes_a_word(make_snag) -> None:
	make_snag()
	session = ChatSession(1)

	session.press(KeyPress("V", "v", ctrl=True), clipboard="Wall too thin")
	session.press(KeyPress("BACK_SPACE", ctrl=True))

	assert session.draft.text == "Wall too "


def test_sending_puts_the_message_into_the_thread_and_empties_the_draft(make_snag) -> None:
	make_snag()
	session = ChatSession(1)
	typed(session, " Gap ")

	assert session.send()
	assert last_entry("S1") == "  user: Gap"
	assert session.draft == ChatDraft()
	assert SnagStore().load(1).gist == "Gap"


def test_an_empty_draft_sends_nothing(make_snag) -> None:
	make_snag()
	session = ChatSession(1)
	typed(session, "   ")

	assert not session.send()
	assert SnagStore().load(1).thread == []


def test_sending_a_reply_reopens_a_closed_snag_and_keeps_history(make_snag) -> None:
	make_snag("Gap")
	session = ChatSession(1)
	typed(session, "Still loose")
	snagtag.update(1, status="closed", message="Fixed")
	assert session.snag.status is Status.CLOSED
	assert session.send()
	assert last_entry("S1") == "  user -> open: Still loose"
	assert session.snag.status is Status.OPEN
	assert len(session.snag.thread) == 3
	assert session.draft == ChatDraft()


def test_a_blank_draft_does_not_reopen_an_archive_entry(make_snag) -> None:
	make_snag("Gap")
	snagtag.update(1, status="closed")
	session = ChatSession(1)
	typed(session, "   ")
	assert not session.send()
	assert session.snag.status is Status.CLOSED


def test_the_draft_waits_for_the_chat_to_open_again(make_snag) -> None:
	make_snag()
	make_snag()
	typed(ChatSession(1), "Half")

	assert ChatSession(1).draft.text == "Half"
	assert ChatSession(2).draft.text == ""


def window_of(snag: Snag, **kwargs) -> ChatWindow:
	return ChatWindow(snag, ChatDraft(), 1.0, REGION, **kwargs)


def test_chat_has_no_manual_status_or_deletion_controls() -> None:
	for status in Status:
		window = window_of(Snag(1, "Scene", status=status))
		assert [button.name for button in window.buttons] == ["dismiss", "send"]
		assert window.high.y - window.low.y <= 110


def test_a_snag_with_several_views_gets_buttons_to_step_through_them(top_view) -> None:
	view = top_view()
	snag = Snag(1, "Scene", views=[view, replace(view, lens=20.0)])

	names = [button.name for button in window_of(snag, view=1).buttons]

	assert names[-2:] == ["previous", "next"]


def test_the_window_sits_in_the_lower_right_corner_beside_the_sidebar() -> None:
	window = window_of(Snag(1, "Scene"), right=300.0)

	assert window.high.x == REGION[0] - 300.0 - 16.0 and window.low.y == 16.0
	assert window.high.x - window.low.x == ChatWindow.WIDTH
	assert window.holds(Vector((window.low.x + 5.0, window.low.y + 5.0)))
	assert not window.holds(Vector((window.high.x + 5.0, window.low.y + 5.0)))


def test_a_button_answers_to_the_pointer_over_it() -> None:
	window = window_of(Snag(1, "Scene"))
	dismiss = window.buttons[0]

	assert window.button_at(dismiss.centre) is dismiss
	assert window.button_at(window.low) is None


def test_a_long_thread_scrolls_inside_a_window_of_at_most_most_of_the_region() -> None:
	snag = Snag(1, "Scene")

	for answer in range(40):
		snag.change(Author.USER, "2026-12-17 12:00", message=f"Answer {answer}")

	window = window_of(snag, scroll=1e6)

	assert window.high.y - window.low.y <= REGION[1] * 0.6 + 1.0
	assert window.content > window.thread
	assert window.scroll == window.content - window.thread


def test_text_breaks_between_words_and_keeps_where_each_line_starts() -> None:
	text = "Wall too thin near the window\nand the door"
	room = TextWrap.width("Wall too thin", 13.0) + 1.0

	lines = TextWrap.lines(text, 13.0, room)

	assert lines[0] == (0, "Wall too thin ")
	assert lines[-1] == (text.index("and"), "and the door")
	assert all(text[start:].startswith(line) for start, line in lines)
	assert all(TextWrap.width(line.rstrip(), 13.0) <= room for _, line in lines)


def test_a_word_wider_than_the_room_breaks_at_its_edge() -> None:
	word = "W" * 60

	lines = TextWrap.lines(word, 13.0, 100.0)

	assert len(lines) > 1 and "".join(line for _, line in lines) == word


def test_the_chat_replaces_the_title_dialog_and_the_popup_card() -> None:
	operators = dir(bpy.ops.snagtag)

	assert "chat" in operators
	assert "title" not in operators and "card" not in operators
