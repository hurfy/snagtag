"""Where a snag's drawing is in the scene now: the strokes follow the anchor wherever it went."""

from typing import ClassVar

from mathutils import Matrix, Vector

from ..core import Snag
from .geometry import ViewGeometry


class SnagPlacement:
	"""The world positions of a snag's strokes.

	Parameters
	----------
	snag : Snag
		Its strokes are in the local coordinates of its anchor, or in world coordinates without one;
		its anchor matrix says where the anchor is.

	The viewport asks at every redraw for the same snags, which the store keeps until they change: their world
	strokes are kept as long as the snag object is the same one.
	"""

	_KEPT = 512
	_kept: ClassVar[dict[tuple[int, int | None], tuple[Snag, list[tuple[list[Vector], float]]]]] = {}

	def __init__(self, snag: Snag) -> None:
		matrix = snag.anchor_matrix
		self._to_world = ViewGeometry.matrix(matrix) if matrix is not None else Matrix.Identity(4)
		self._snag = snag

	def strokes(self, view: int | None = None) -> list[tuple[list[Vector], float]]:
		"""Return each stroke as world points and its width in pixels: those of the snag's view ``view``, or all."""

		key = (id(self._snag), view)
		kept = self._kept.get(key)

		if kept is not None and kept[0] is self._snag:
			return kept[1]

		strokes = self._snag.strokes if view is None else self._snag.strokes_of(view)
		world = [([self._to_world @ Vector(point) for point in stroke.points], stroke.thickness) for stroke in strokes]

		if len(self._kept) >= self._KEPT:
			self._kept.clear()

		# The snag stays in the entry, so its id is not given to another object while the entry lives
		self._kept[key] = (self._snag, world)
		return world

	def samples(self, count: int) -> list[Vector]:
		"""Return up to ``count`` points spread evenly along the drawing of the first view, its ends among them."""

		points = [point for stroke in self._snag.strokes_of(0) for point in stroke.points]
		count = min(count, len(points))

		if count < 2:
			return [self._to_world @ Vector(point) for point in points[:count]]

		step = (len(points) - 1) / (count - 1)
		return [self._to_world @ Vector(points[round(index * step)]) for index in range(count)]

	def centre(self) -> Vector | None:
		"""Return the middle of the stroke points of the first view, where the badge goes; None without strokes."""

		points = [point for line, _ in self.strokes(0) for point in line]

		if not points:
			return None

		return sum(points, Vector()) / len(points)
