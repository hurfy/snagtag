"""The colours of snags: one per status, as bright as marking tape."""

from typing import ClassVar

from ..core import Status

type Colour = tuple[float, float, float, float]


class StatusPalette:
	"""The colour a snag is drawn in: its strokes, label and badge share it."""

	_COLOURS: ClassVar[dict[Status, Colour]] = {
		Status.OPEN: (0.16, 0.5, 1.0, 1.0),
		Status.WIP: (1.0, 0.85, 0.1, 1.0),
		Status.QUESTION: (1.0, 0.5, 0.05, 1.0),
		Status.WAITING: (0.2, 0.85, 0.3, 1.0),
		Status.CLOSED: (0.55, 0.55, 0.55, 1.0),
	}

	@classmethod
	def label(cls, status: Status) -> str:
		"""Short status name used in the panel, card and chat."""

		return status.name if status is Status.WIP else status.value.capitalize()

	@classmethod
	def colour(cls, status: Status) -> Colour:
		"""Return the RGBA colour of ``status``, display values from 0 to 1."""

		return cls._COLOURS[status]

	@staticmethod
	def faded(colour: Colour, opacity: float) -> Colour:
		"""Return ``colour`` with its alpha scaled by ``opacity`` from 0 to 1."""

		red, green, blue, alpha = colour
		return red, green, blue, alpha * opacity
