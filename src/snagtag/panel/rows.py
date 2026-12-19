"""What the panel's list shows: which snags pass its filter, and how a row of one looks."""

from typing import Any, ClassVar

from ..core import Snag, Status
from ..storage import SnagStore
from ..storage.data import SnagData
from ..viewport.palette import StatusPalette


class SnagFilter:
	"""The list filter: the snags still in work, one status, or the archive of closed snags.

	Parameters
	----------
	name : str
		``active``, ``archive`` or a status name.
	"""

	ACTIVE = "active"
	ARCHIVE = "archive"

	def __init__(self, name: str, query: str = "") -> None:
		self._name = name
		self._query = query.strip().casefold()

	@classmethod
	def items(cls) -> list[tuple[str, str, str]]:
		"""Return the filter choices as Blender enum items."""

		statuses = [(status.value, StatusPalette.label(status), f"Only {status.value} snags") for status in Status]
		active = (cls.ACTIVE, "Active", "Every snag but the closed ones")
		archive = (cls.ARCHIVE, "Archive", "The closed snags")
		return [active, *(item for item in statuses if item[0] != Status.CLOSED.value), archive]

	def _accepts(self, status: str) -> bool:
		if self._name == self.ACTIVE:
			return status != Status.CLOSED

		if self._name == self.ARCHIVE:
			return status == Status.CLOSED

		return status == self._name

	def shows(self, snag: Snag | SnagData) -> bool:
		"""Filter directly on stored fields. Never unpack stroke points to draw a UI list."""

		if not self._accepts(snag.status):
			return False

		query = self._query

		if not query or query in str(snag.number) or query == f"#{snag.number}":
			return True

		if isinstance(snag, SnagData) and query in snag.title.casefold():
			return True

		return any(query in entry.text.casefold() for entry in snag.thread)

	def nearest(self, snags: Any, index: int) -> int:
		"""Keep the selected row when visible, otherwise prefer the next match, then the previous."""

		index = min(max(0, index), len(snags))

		for i in range(index, len(snags)):
			if self.shows(snags[i]):
				return i

		for i in range(index - 1, -1, -1):
			if self.shows(snags[i]):
				return i

		return 0


class SnagRow:
	"""One row of the list: the snag's number and first line, its status colour, and the orphan icon.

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

	def __init__(self, snag: Snag | SnagData) -> None:
		self.number = snag.number
		self.status = Status(snag.status)

		if isinstance(snag, Snag):
			self.gist = snag.gist
			self.orphan = snag.orphan
		else:
			first = snag.title.strip() or next((entry.text.strip() for entry in snag.thread if entry.text.strip()), "")
			self.gist = first.splitlines()[0] if first else ""
			scene: Any = snag.id_data
			self.orphan = SnagStore.orphan(scene, snag.anchor)

	@property
	def text(self) -> str:
		"""The number and the first line of the first message."""

		return f"{self.number} {self.gist}".rstrip()

	@property
	def icon(self) -> Any:  # fake-bpy-module types icons as a literal union, which a str does not fit
		"""The icon in the status colour."""

		return self._ICONS[self.status]

	@property
	def orphan_icon(self) -> Any:  # fake-bpy-module types icons as a literal union, which a str does not fit
		"""``UNLINKED`` for an orphan, whose object is gone, else ``NONE``."""

		return "UNLINKED" if self.orphan else "NONE"
