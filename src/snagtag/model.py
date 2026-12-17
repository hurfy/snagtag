"""Snags without Blender: status rights, the thread and the dict form kept in the JSON copy."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, ClassVar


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
	title : str
		The label text, may be empty.
	scene : str
		Name of the scene the snag belongs to.
	objects : list of str
		Names of the objects the snag covers.
	status : Status
		Where the snag is in its review.
	thread : list of Entry
		Messages and status changes, oldest first.
	"""

	_SETTERS: ClassVar[dict[Status, Author]] = {
		Status.OPEN: Author.USER,
		Status.CLOSED: Author.USER,
		Status.WIP: Author.AGENT,
		Status.QUESTION: Author.AGENT,
		Status.WAITING: Author.AGENT,
	}

	number: int
	title: str
	scene: str
	objects: list[str] = field(default_factory=list)
	status: Status = Status.OPEN
	thread: list[Entry] = field(default_factory=list)

	@property
	def name(self) -> str:
		"""The readable id, ``S<number>``."""

		return f"S{self.number}"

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

		if status is None and not message:
			raise SnagError("Nothing to change: pass status, message or both")

		self._check(author, status)

		if status == self.status:
			status = None

		if status is None and not message:
			return

		if status is not None:
			self.status = status

		self.thread.append(Entry(author, time, message, status))

	def _check(self, author: Author, status: Status | None) -> None:
		if author is Author.AGENT and self.status is Status.CLOSED:
			raise SnagError(f"{self.name} is closed: only the user closes or reopens a snag")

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
			"title": self.title,
			"scene": self.scene,
			"status": str(self.status),
			"objects": list(self.objects),
			"thread": [entry.to_dict() for entry in self.thread],
		}

	@classmethod
	def from_dict(cls, data: dict[str, Any]) -> Snag:
		"""Build a snag from ``to_dict`` data."""

		return cls(
			number=data["number"],
			title=data["title"],
			scene=data["scene"],
			objects=list(data["objects"]),
			status=Status(data["status"]),
			thread=[Entry.from_dict(entry) for entry in data["thread"]],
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


class SnagCopy:
	"""The copy of a file's snags written beside the .blend on every save."""

	VERSION = 1

	@staticmethod
	def path_for(blend_path: str) -> Path | None:
		"""Return ``<name>.snags/snags.json`` beside the .blend, None for an unsaved file."""

		if not blend_path:
			return None

		blend = Path(blend_path)
		return blend.with_name(f"{blend.stem}.snags") / "snags.json"

	@classmethod
	def write(cls, path: Path, snags: list[Snag]) -> None:
		"""Write ``snags`` to ``path``, creating its folder."""

		data = {"version": cls.VERSION, "snags": [snag.to_dict() for snag in snags]}

		path.parent.mkdir(parents=True, exist_ok=True)
		path.write_text(json.dumps(data, ensure_ascii=False, indent="\t") + "\n", encoding="utf-8", newline="\n")

	@staticmethod
	def read(path: Path) -> list[Snag]:
		"""Read the snags written by ``write``."""

		data = json.loads(path.read_text(encoding="utf-8"))
		return [Snag.from_dict(snag) for snag in data["snags"]]
