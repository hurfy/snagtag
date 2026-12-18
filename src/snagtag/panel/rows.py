"""What the panel's list shows: which snags pass its filter, and how a row of one looks."""

from typing import Any, ClassVar

from ..core import Snag, Status


class SnagFilter:
	"""The list filter: the snags still in work, one status, or the archive of closed snags.

	Parameters
	----------
	name : str
		``active``, ``archive`` or a status name.
	"""

	ACTIVE = "active"
	ARCHIVE = "archive"

	def __init__(self, name: str) -> None:
		self._name = name

	@classmethod
	def items(cls) -> list[tuple[str, str, str]]:
		"""Return the filter choices as Blender enum items."""

		statuses = [(status.value, status.value.capitalize(), f"Only {status.value} snags") for status in Status]
		active = (cls.ACTIVE, "Active", "Every snag but the closed ones")
		archive = (cls.ARCHIVE, "Archive", "The closed snags")
		return [active, *(item for item in statuses if item[0] != Status.CLOSED.value), archive]

	def shows(self, snag: Snag) -> bool:
		"""Tell whether the list shows ``snag``."""

		if self._name == self.ACTIVE:
			return snag.status is not Status.CLOSED

		if self._name == self.ARCHIVE:
			return snag.status is Status.CLOSED

		return snag.status.value == self._name


class SnagRow:
	"""One row of the list: the snag's number and first line, its status colour, the orphan icon and its answers.

	Parameters
	----------
	snag : Snag
		The snag of the row.
	"""

	_ICONS: ClassVar[dict[Status, str]] = {
		Status.OPEN: "STRIP_COLOR_05",
		Status.WIP: "STRIP_COLOR_03",
		Status.QUESTION: "STRIP_COLOR_02",
		Status.WAITING: "STRIP_COLOR_04",
		Status.CLOSED: "STRIP_COLOR_09",
	}

	def __init__(self, snag: Snag) -> None:
		self._snag = snag

	@property
	def text(self) -> str:
		"""The number and the first line of the first message."""

		return self._snag.headline

	@property
	def icon(self) -> Any:  # fake-bpy-module types icons as a literal union, which a str does not fit
		"""The icon in the status colour."""

		return self._ICONS[self._snag.status]

	@property
	def orphan_icon(self) -> Any:  # fake-bpy-module types icons as a literal union, which a str does not fit
		"""``UNLINKED`` for an orphan, whose object is gone, else ``NONE``."""

		return "UNLINKED" if self._snag.orphan else "NONE"

	@property
	def choices(self) -> list[Status]:
		"""The statuses the user can set: close any snag not closed, return to open a waiting or closed one."""

		status = self._snag.status
		closing = [Status.CLOSED] if status is not Status.CLOSED else []
		opening = [Status.OPEN] if status in (Status.WAITING, Status.CLOSED) else []
		return closing + opening
