"""The card beside a badge: the snag's title and thread, to read while the pointer rests on the badge."""

import blf

from snagtag.core import Author, Snag, Status
from snagtag.viewport import BadgeCard

NOON = "2026-12-17T12:00"


def _snag() -> Snag:
	return Snag(number=3, title="Gap", scene="Scene", objects=["Wall"])


def _texts(snag: Snag) -> list[str]:
	return [line.text for line in BadgeCard(snag, 1.0).lines()]


def test_the_card_says_the_headline_then_each_entry_under_its_byline() -> None:
	snag = _snag()
	snag.change(Author.AGENT, NOON, status=Status.WAITING, message="Thickened to 20 cm")
	snag.change(Author.USER, NOON, message="Thanks")

	assert _texts(snag) == [
		"3 Gap",
		"agent -> waiting, 2026-12-17T12:00",
		"Thickened to 20 cm",
		"user, 2026-12-17T12:00",
		"Thanks",
	]


def test_a_snag_without_messages_says_so() -> None:
	assert _texts(_snag()) == ["3 Gap", "No messages yet"]


def test_a_long_message_breaks_between_words_to_fit_the_card() -> None:
	snag = _snag()
	message = " ".join(["thicken"] * 40)
	snag.change(Author.USER, NOON, message=message)

	lines = _texts(snag)[2:]
	blf.size(0, 11)

	assert len(lines) > 1
	assert " ".join(lines) == message
	assert all(blf.dimensions(0, line)[0] < BadgeCard.WIDTH for line in lines)


def test_a_word_wider_than_the_card_breaks_at_its_edge() -> None:
	snag = _snag()
	word = "W" * 120
	snag.change(Author.USER, NOON, message=word)

	lines = _texts(snag)[2:]

	assert len(lines) > 1
	assert "".join(lines) == word


def test_a_long_thread_keeps_its_latest_lines() -> None:
	snag = _snag()

	for answer in range(1, 21):
		snag.change(Author.USER, NOON, message=f"Answer {answer}")

	lines = _texts(snag)

	assert lines[:2] == ["3 Gap", "…"]
	assert lines[-2:] == ["user, 2026-12-17T12:00", "Answer 20"]
	assert "Answer 1" not in lines
