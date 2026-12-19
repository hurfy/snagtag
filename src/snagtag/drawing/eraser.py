"""The eraser brush under the cursor, a red disc with a dashed rim."""

import math
from typing import Any

import gpu
from mathutils import Vector

from ..viewport.palette import Colour
from ..viewport.ui import Canvas


class EraserBrush:
	"""Match Blender's Annotate brush using the same round outline as waiting badges."""

	FILL: Colour = (1.0, 100 / 255, 100 / 255, 20 / 255)
	RIM: Colour = (1.0, 0.39, 0.39, 0.78)
	DASH = 12.0

	def paint(self, centre: Vector, radius: float) -> None:
		extent = Vector((radius, radius))
		dashes = max(4, round(math.tau * radius / self.DASH))
		before: Any = gpu.state.blend_get()

		try:
			Canvas(1.0).box(centre - extent, centre + extent, radius, self.FILL, self.RIM, dashes=dashes)
		finally:
			gpu.state.blend_set(before)
