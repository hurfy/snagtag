"""The badge of a snag: a dark disc with the snag's number, ringed in its status colour, dashed while it waits."""

import blf
import gpu
from mathutils import Vector

from ..core import Snag, Status
from .painter import SmoothPen
from .palette import Colour, StatusPalette


class BadgePainter:
	"""Draws badges in pixel coordinates, as the viewport's POST_PIXEL handlers draw.

	Parameters
	----------
	radius : float
		Outer radius of the ring in pixels at the interface scale 1.
	scale : float
		Interface scale: the badge, its ring and its text grow with it.
	"""

	_SIDES = 48
	_DASH = 3
	_RING = 2.0
	_FILL: Colour = (0.08, 0.08, 0.08, 1.0)
	_TEXT: Colour = (0.95, 0.95, 0.95, 1.0)
	_FONT_SIZE = 11

	def __init__(self, radius: float, scale: float) -> None:
		self._outer = radius * scale
		self._inner = self._outer - self._RING * scale
		self._font_size = self._FONT_SIZE * scale
		_, _, width, height = gpu.state.viewport_get()
		self._pen = SmoothPen((width, height))

	def paint(self, centre: Vector, snag: Snag, opacity: float) -> None:
		"""Draw the badge of ``snag`` with its middle at the pixel ``centre`` and ``opacity`` from 0 to 1."""

		dash = self._DASH if snag.status is Status.WAITING else 0
		colour = StatusPalette.faded(StatusPalette.colour(snag.status), opacity)

		gpu.state.blend_set("ALPHA")
		# The disc reaches the middle of the ring, so no gap shows between them
		self._pen.discs([(centre, (self._inner + self._outer) / 2.0)], StatusPalette.faded(self._FILL, opacity))
		self._pen.ring(centre, (self._inner, self._outer), self._SIDES, colour, dash)
		gpu.state.blend_set("NONE")

		font = 0
		number = str(snag.number)
		blf.size(font, self._font_size)
		width, height = blf.dimensions(font, number)
		blf.color(font, *StatusPalette.faded(self._TEXT, opacity))
		blf.position(font, round(centre.x - width / 2.0), round(centre.y - height / 2.0), 0)
		blf.draw(font, number)
