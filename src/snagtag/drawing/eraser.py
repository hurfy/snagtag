"""The eraser brush under the cursor, drawn the way Annotate draws its own: a pale red disc with a dashed red rim."""

import math

import gpu
from gpu_extras.batch import batch_for_shader
from mathutils import Vector

from ..viewport.palette import Colour


class EraserBrush:
	"""Paints the eraser at a pixel of the region, in Annotate's colours."""

	FILL: Colour = (1.0, 100 / 255, 100 / 255, 20 / 255)
	RIM: Colour = (1.0, 0.39, 0.39, 0.78)
	DASH = 12.0
	SEGMENTS = 40

	def __init__(self) -> None:
		self._fill = gpu.shader.from_builtin("UNIFORM_COLOR")
		self._rim = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")

	def paint(self, centre: Vector, radius: float, size: tuple[int, int]) -> None:
		"""Draw the brush around ``centre`` in the pixels of a region of ``size``.

		Parameters
		----------
		centre : Vector
			The cursor in region pixels.
		radius : float
			Brush radius in pixels.
		size : tuple of int
			Width and height of the region in pixels.
		"""

		gpu.state.blend_set("ALPHA")

		rim = [self._around(centre, radius, step / self.SEGMENTS) for step in range(self.SEGMENTS + 1)]
		disc = [
			corner for start, end in zip(rim, rim[1:], strict=False) for corner in ((centre.x, centre.y), start, end)
		]
		batch = batch_for_shader(self._fill, "TRIS", {"pos": disc})
		self._fill.uniform_float("color", self.FILL)
		batch.draw(self._fill)

		batch = batch_for_shader(self._rim, "LINES", {"pos": self._dashes(centre, radius)})
		self._rim.uniform_float("viewportSize", size)
		self._rim.uniform_float("lineWidth", 1.0)
		self._rim.uniform_float("color", self.RIM)
		batch.draw(self._rim)

		gpu.state.blend_set("NONE")

	def _dashes(self, centre: Vector, radius: float) -> list[tuple[float, float, float]]:
		"""Line pairs of the rim: dashes and gaps of half the dash length each, as Annotate's dashed shader."""

		dashes = max(4, round(math.tau * radius / self.DASH))
		pieces = 3
		points = []

		for dash in range(dashes):
			for piece in range(pieces):
				start = (dash + piece / pieces / 2) / dashes
				end = (dash + (piece + 1) / pieces / 2) / dashes
				points += [self._around(centre, radius, start), self._around(centre, radius, end)]

		return [(x, y, 0.0) for x, y in points]

	@staticmethod
	def _around(centre: Vector, radius: float, turn: float) -> tuple[float, float]:
		angle = math.tau * turn
		return (centre.x + math.cos(angle) * radius, centre.y + math.sin(angle) * radius)
