"""A snag without Blender: status rights, the thread and the dict form."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any, ClassVar

from .view import Matrix4, Stroke, Viewpoint


class SnagError(Exception):
	"""A request the snag rules refuse; the text says what to do instead."""


class Status(StrEnum):
	"""Where a snag is in its review."""

	OPEN = "open"
	WIP = "wip"
	QUESTION = "question"
	WAITING = "waiting"
	CLOSED = "closed"

	@classmethod
	def parse(cls, value: str | Status) -> Status:
		"""Return the status named by ``value`` or explain which names exist."""

		try:
			return cls(value)
		except ValueError:
			names = ", ".join(cls)
			raise SnagError(f"Unknown status {value!r}: use one of {names}") from None


class Author(StrEnum):
	"""Who wrote a thread entry."""

	USER = "user"
	AGENT = "agent"


@dataclass(frozen=True)
class Entry:
	"""One thread entry: a message, a status change or both.

	Attributes
	----------
	author : Author
		Who wrote it.
	time : str
		Local time, ISO format to the minute.
	text : str
		The message, empty for a bare status change.
	status : Status or None
		The new status, None when the status stayed.
	"""

	author: Author
	time: str
	text: str = ""
	status: Status | None = None

	@property
	def byline(self) -> str:
		"""Who wrote the entry and when, with the status it set: ``agent -> waiting, 2026-12-17T12:00``."""

		who = f"{self.author} -> {self.status}" if self.status else str(self.author)
		return f"{who}, {self.time}"

	def caption(self, today: str) -> str:
		"""The small line under the message in a chat: ``you · 12:00``, ``agent → waiting · 12-16 09:30``.

		The day shows only when it is not ``today``, an ISO date. A bare status change is only this line.
		"""

		day, _, clock = self.time.replace("T", " ").partition(" ")
		when = clock[:5] if day == today else f"{day[5:]} {clock[:5]}".strip()
		who = "agent" if self.author is Author.AGENT else "you"
		status = f" → {self.status}" if self.status else ""
		return f"{who}{status} · {when}"

	def to_dict(self) -> dict[str, Any]:
		"""Return the entry as plain JSON data."""

		return {
			"author": str(self.author),
			"time": self.time,
			"text": self.text,
			"status": str(self.status) if self.status else None,
		}

	@staticmethod
	def now() -> str:
		"""Return the local time as entries keep it: ISO format to the minute."""

		return datetime.now().isoformat(sep=" ", timespec="minutes")

	@classmethod
	def from_dict(cls, data: dict[str, Any]) -> Entry:
		"""Build an entry from ``to_dict`` data."""

		status = data.get("status")
		return cls(Author(data["author"]), data["time"], data.get("text", ""), Status(status) if status else None)


@dataclass
class Snag:
	"""One remark of the user about one problem in the scene.

	Attributes
	----------
	number : int
		Unique in the file and never reused; the snag is called ``S<number>``.
	scene : str
		Name of the scene the snag belongs to.
	objects : list of str
		Names of the objects the snag covers.
	status : Status
		Where the snag is in its review.
	thread : list of Entry
		Messages and status changes, oldest first. The first message says what the snag is about.
	views : list of Viewpoint
		The views the snag was drawn from, first one first; empty for a snag made without drawing.
	strokes : list of Stroke
		The drawing, in the anchor's local coordinates, or world coordinates without an anchor; each
		stroke names its view.
	anchor : str or None
		Name of the object the snag moves with; None when the strokes cover no object.
	orphan : bool
		The anchor is gone from the scene; the snag stays where it last was.
	anchor_matrix : tuple of float or None
		The anchor's world matrix row by row, where it is now or last was; not part of the copy.
	"""

	_SETTERS: ClassVar[dict[Status, Author]] = {
		Status.OPEN: Author.USER,
		Status.CLOSED: Author.AGENT,
		Status.WIP: Author.AGENT,
		Status.QUESTION: Author.AGENT,
		Status.WAITING: Author.AGENT,
	}

	number: int
	scene: str
	objects: list[str] = field(default_factory=list)
	status: Status = Status.OPEN
	thread: list[Entry] = field(default_factory=list)
	views: list[Viewpoint] = field(default_factory=list)
	strokes: list[Stroke] = field(default_factory=list)
	anchor: str | None = None
	orphan: bool = False
	anchor_matrix: Matrix4 | None = field(default=None, compare=False, repr=False)

	@property
	def name(self) -> str:
		"""The readable id, ``S<number>``."""

		return f"S{self.number}"

	@property
	def viewpoint(self) -> Viewpoint | None:
		"""The first view: a jump to the snag goes there; None for a snag made without drawing."""

		return self.views[0] if self.views else None

	def view_of(self, view: Viewpoint) -> int | None:
		"""Return the number of the snag's view that ``view`` matches, from 0; None when it matches none."""

		return next((number for number, own in enumerate(self.views) if own.matches(view)), None)

	def strokes_of(self, view: int) -> list[Stroke]:
		"""Return the strokes drawn from the snag's view ``view``."""

		return [stroke for stroke in self.strokes if stroke.view == view]

	@property
	def gist(self) -> str:
		"""The first line of the first message, empty while the thread has none."""

		text = next((entry.text for entry in self.thread if entry.text.strip()), "")
		return text.strip().splitlines()[0] if text.strip() else ""

	@property
	def headline(self) -> str:
		"""The number and the gist, as the list and the label show them."""

		return f"{self.number} {self.gist}".rstrip()

	def change(self, author: Author, time: str, status: Status | None = None, message: str = "") -> None:
		"""Change the status and add a message as one thread entry.

		Parameters
		----------
		author : Author
			Who makes the change; each status has one author who may set it.
		time : str
			Time stamped on the entry, see ``Entry.now``.
		status : Status, optional
			The new status; the current one again changes nothing.
		message : str, optional
			Text for the thread.

		Raises
		------
		SnagError
			When the author may not set this status or touch this snag, or nothing would change.
		"""

		if not message.strip():
			message = ""

		if status is None and not message:
			raise SnagError("Nothing to change: pass status, message or both")

		self.check(author, status, message)

		# A reply and its automatic transition are a single entry and a single undo step.
		if self.status is Status.CLOSED and message:
			status = Status.OPEN

		if status == self.status:
			status = None

		if status is None and not message:
			return

		if status is not None:
			self.status = status

		self.thread.append(Entry(author, time, message, status))

	def check(self, author: Author, status: Status | None = None, message: str = "") -> None:
		"""Refuse when ``author`` may not touch this snag or set ``status``.

		Raises
		------
		SnagError
			Saying who may do it instead.
		"""

		if self.status is Status.CLOSED and not message.strip():
			if status is Status.CLOSED and author is Author.AGENT:
				return

			raise SnagError(f"{self.name} is closed: send a message to reopen it")

		if status is None or self._SETTERS[status] is author:
			return

		owner = self._SETTERS[status]
		own = [str(other) for other in self.settable_by(author)]
		own_text = " or ".join([", ".join(own[:-1]), own[-1]]) if len(own) > 1 else own[0]
		raise SnagError(f"{self.name}: only the {owner} sets {status}; the {author} sets {own_text}")

	@classmethod
	def settable_by(cls, author: Author) -> list[Status]:
		"""Return the statuses ``author`` may set."""

		return [status for status, setter in cls._SETTERS.items() if setter is author]

	def to_dict(self) -> dict[str, Any]:
		"""Return the snag as plain JSON data."""

		return {
			"number": self.number,
			"name": self.name,
			"scene": self.scene,
			"status": str(self.status),
			"objects": list(self.objects),
			"thread": [entry.to_dict() for entry in self.thread],
			"views": [view.to_dict() for view in self.views],
			"strokes": [stroke.to_dict() for stroke in self.strokes],
			"anchor": self.anchor,
			"orphan": self.orphan,
		}

	@classmethod
	def from_dict(cls, data: dict[str, Any]) -> Snag:
		"""Build a snag from ``to_dict`` data.

		Older copies keep one ``viewpoint`` or no drawing at all, and a ``title``, which becomes the first message.
		"""

		views = data.get("views")

		if views is None:
			views = [data["viewpoint"]] if data.get("viewpoint") else []

		thread = [Entry.from_dict(entry) for entry in data["thread"]]

		if data.get("title"):
			thread.insert(0, Entry(Author.USER, thread[0].time if thread else Entry.now(), data["title"]))

		return cls(
			number=data["number"],
			scene=data["scene"],
			objects=list(data["objects"]),
			status=Status(data["status"]),
			thread=thread,
			views=[Viewpoint.from_dict(view) for view in views],
			strokes=[Stroke.from_dict(stroke) for stroke in data.get("strokes", [])],
			anchor=data.get("anchor"),
			orphan=data.get("orphan", False),
		)


class SnagNumber:
	"""Reads the snag a caller names: ``"S3"``, ``"s3"`` or ``3``."""

	_HINT = "name a snag like 'S3' or by its number 3; find() lists them"

	@classmethod
	def parse(cls, value: str | int) -> int:
		"""Return the snag number named by ``value``.

		Raises
		------
		SnagError
			When ``value`` names no snag number.
		"""

		if isinstance(value, bool):
			raise SnagError(f"{value!r} is not a snag: {cls._HINT}")

		text = str(value).strip().upper().removeprefix("S")

		if not text.isdigit() or int(text) == 0:
			raise SnagError(f"{value!r} is not a snag: {cls._HINT}")

		return int(text)
