"""Status rights and the thread of a snag."""

import pytest

from snagtag.core import Author, Snag, SnagError, Status

NOON = "2026-12-17T12:00"


def open_snag() -> Snag:
	return Snag(number=3, title="Wall too thin", scene="Scene", objects=["Wall"])


def test_a_new_snag_is_open_and_named_by_its_number() -> None:
	snag = open_snag()

	assert snag.status is Status.OPEN
	assert snag.name == "S3"
	assert snag.thread == []


def test_agent_takes_a_snag_into_work_with_one_entry() -> None:
	snag = open_snag()

	snag.change(Author.AGENT, NOON, status=Status.WIP, message="Looking at it")

	assert snag.status is Status.WIP
	assert len(snag.thread) == 1
	entry = snag.thread[0]
	assert (entry.author, entry.time, entry.status, entry.text) == (Author.AGENT, NOON, Status.WIP, "Looking at it")


@pytest.mark.parametrize("status", [Status.OPEN, Status.CLOSED])
def test_agent_cannot_open_or_close(status: Status) -> None:
	snag = open_snag()
	snag.change(Author.AGENT, NOON, status=Status.WIP)

	with pytest.raises(SnagError, match="only the user"):
		snag.change(Author.AGENT, NOON, status=status)

	assert snag.status is Status.WIP
	assert len(snag.thread) == 1


@pytest.mark.parametrize("status", [Status.WIP, Status.QUESTION, Status.WAITING])
def test_user_cannot_set_the_agents_statuses(status: Status) -> None:
	snag = open_snag()

	with pytest.raises(SnagError, match="only the agent"):
		snag.change(Author.USER, NOON, status=status)


def test_agent_cannot_touch_a_closed_snag() -> None:
	snag = open_snag()
	snag.change(Author.USER, NOON, status=Status.CLOSED)

	with pytest.raises(SnagError, match="S3 is closed: only the user closes or reopens a snag"):
		snag.change(Author.AGENT, NOON, message="Still there?")


def test_user_returns_a_waiting_snag_with_a_message() -> None:
	snag = open_snag()
	snag.change(Author.AGENT, NOON, status=Status.WAITING, message="Thickened to 20 cm")

	snag.change(Author.USER, NOON, status=Status.OPEN, message="Still thin on the left")

	assert snag.status is Status.OPEN
	assert [entry.author for entry in snag.thread] == [Author.AGENT, Author.USER]


def test_an_entry_signs_with_its_author_its_time_and_the_status_it_set() -> None:
	snag = open_snag()
	snag.change(Author.AGENT, NOON, status=Status.WAITING, message="Thickened to 20 cm")

	snag.change(Author.USER, NOON, message="Thanks")

	assert [entry.byline for entry in snag.thread] == ["agent -> waiting, 2026-12-17T12:00", "user, 2026-12-17T12:00"]


def test_a_message_alone_keeps_the_status() -> None:
	snag = open_snag()

	snag.change(Author.AGENT, NOON, message="Which wall do you mean?")

	assert snag.status is Status.OPEN
	assert snag.thread[0].status is None


def test_setting_the_same_status_adds_no_status_change() -> None:
	snag = open_snag()
	snag.change(Author.AGENT, NOON, status=Status.WIP)

	snag.change(Author.AGENT, NOON, status=Status.WIP, message="Still on it")

	assert snag.thread[1].status is None
	assert snag.thread[1].text == "Still on it"


def test_repeating_the_status_alone_adds_no_entry() -> None:
	snag = open_snag()
	snag.change(Author.AGENT, NOON, status=Status.WIP)

	snag.change(Author.AGENT, NOON, status=Status.WIP)

	assert len(snag.thread) == 1


def test_a_change_needs_a_status_or_a_message() -> None:
	with pytest.raises(SnagError, match="pass status, message or both"):
		open_snag().change(Author.AGENT, NOON)


def test_a_snag_survives_its_dict_form() -> None:
	snag = open_snag()
	snag.change(Author.AGENT, NOON, status=Status.QUESTION, message="Which side?")

	again = Snag.from_dict(snag.to_dict())

	assert again == snag
