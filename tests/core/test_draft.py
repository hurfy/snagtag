"""The message being typed in a snag's chat."""

from snagtag.core import ChatDraft


def test_letters_go_in_at_the_caret() -> None:
	draft = ChatDraft()
	draft.type("Gap wall")
	draft.move(-4)
	draft.type("in ")

	assert (draft.text, draft.caret) == ("Gap in wall", 7)


def test_backspace_deletes_a_letter_or_the_word_before_the_caret() -> None:
	draft = ChatDraft()
	draft.type("Gap in the wall  ")

	draft.back(word=True)
	assert draft.text == "Gap in the "

	draft.back()
	assert (draft.text, draft.caret) == ("Gap in the", 10)


def test_delete_takes_the_letter_after_the_caret_and_the_caret_stays() -> None:
	draft = ChatDraft()
	draft.type("Gaps")
	draft.move(-1)
	draft.forward()

	assert (draft.text, draft.caret) == ("Gap", 3)


def test_the_caret_stops_at_the_ends_and_home_and_end_keep_to_its_line() -> None:
	draft = ChatDraft()
	draft.type("first\r\nsecond")

	draft.home()
	assert draft.caret == 6

	draft.move(-100)
	draft.end()
	assert (draft.text, draft.caret) == ("first\nsecond", 5)


def test_taking_the_message_trims_it_and_empties_the_draft() -> None:
	draft = ChatDraft()
	draft.type("  Gap here \n")

	assert draft.take() == "Gap here"
	assert (draft.text, draft.caret) == ("", 0)
