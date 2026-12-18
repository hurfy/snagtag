"""What a viewport shows of each snag: its drawing at its viewpoint, a badge anywhere else."""

from collections.abc import Hashable
from dataclasses import dataclass

from .snag import Snag, Status
from .view import Viewpoint


class SnagSight:
	"""Tells how a viewport looking from ``view`` shows a snag.

	Parameters
	----------
	view : Viewpoint
		Where the viewport looks from now, with the objects it isolates in Local View.
	"""

	def __init__(self, view: Viewpoint) -> None:
		self._view = view

	def drawing(self, snag: Snag) -> bool:
		"""Tell whether the snag shows its strokes and label: the view is at one of its views."""

		return self.view(snag) is not None

	def view(self, snag: Snag) -> int | None:
		"""Return the snag's view the viewport is at, None when it is at none or the snag is closed."""

		return None if snag.status is Status.CLOSED else snag.view_of(self._view)

	def badge(self, snag: Snag) -> bool:
		"""Tell whether the snag shows as a badge: it has a drawing, is not at its viewpoint and its objects show."""

		if snag.status is Status.CLOSED or not snag.strokes or self.drawing(snag):
			return False

		return not self._view.local_view or bool(self._objects(snag) & set(self._view.local_view))

	@staticmethod
	def _objects(snag: Snag) -> set[str]:
		if snag.objects:
			return set(snag.objects)

		return {name for view in snag.views for name in view.local_view}


@dataclass
class _Level:
	value: float
	time: float
	shown: bool


class Fade:
	"""Fades drawings in as the view arrives at them and out as it leaves.

	Parameters
	----------
	seconds : float
		How long a drawing takes to fade fully in or out.
	"""

	def __init__(self, seconds: float) -> None:
		self._seconds = seconds
		self._levels: dict[Hashable, _Level] = {}

	def level(self, key: Hashable, shown: bool, now: float) -> float:
		"""Return how opaque drawing ``key`` is at time ``now``, 0 to 1, as it heads to shown or hidden.

		Parameters
		----------
		key : hashable
			The drawing; a new one starts hidden.
		shown : bool
			Whether the drawing should show now.
		now : float
			The time in seconds.
		"""

		level = self._levels.get(key)

		if level is None:
			level = self._levels[key] = _Level(0.0, now, shown)

		step = (now - level.time) / self._seconds
		value = min(1.0, level.value + step) if shown else max(0.0, level.value - step)
		self._levels[key] = _Level(value, now, shown)

		if value == 0.0 and not shown:
			del self._levels[key]

		return value
