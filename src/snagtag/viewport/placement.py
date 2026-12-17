"""Where a snag's drawing is in the scene now: the strokes follow the anchor wherever it went."""

from typing import Any

import bpy
from mathutils import Matrix, Vector

from ..core import Snag


class SnagPlacement:
	"""The world positions of a snag's strokes.

	Parameters
	----------
	snag : Snag
		Its strokes are in the local coordinates of its anchor, or in world coordinates without one.
	"""

	def __init__(self, snag: Snag) -> None:
		# fake-bpy-module 5.1 does not type BlendDataObjects as a collection
		objects: Any = bpy.data.objects
		anchor = objects.get(snag.anchor) if snag.anchor else None

		self._to_world: Matrix = anchor.matrix_world.copy() if anchor else Matrix.Identity(4)
		self._snag = snag

	def strokes(self) -> list[tuple[list[Vector], float]]:
		"""Return each stroke as world points and its width in pixels."""

		return [
			([self._to_world @ Vector(point) for point in stroke.points], stroke.thickness)
			for stroke in self._snag.strokes
		]

	def centre(self) -> Vector | None:
		"""Return the middle of all stroke points, None without strokes."""

		points = [point for line, _ in self.strokes() for point in line]

		if not points:
			return None

		return sum(points, Vector()) / len(points)
