"""World-space strokes and projected label positions shared by draw and hit-test passes."""

from dataclasses import dataclass, field
from typing import ClassVar
from weakref import ReferenceType, ref

from mathutils import Matrix, Vector

from ..core import Snag, Viewpoint
from ..core.view import Vector2
from .geometry import ViewGeometry
from .painter import StrokePainter

type Lines = list[tuple[list[Vector], float]]


@dataclass
class _World:
	"""Derived data for a read-only snag snapshot. Never retain the snapshot here."""

	matrix: Matrix
	painter: StrokePainter = field(default_factory=StrokePainter)
	lines: dict[int | None, Lines] = field(default_factory=dict)
	centre: Vector | None = None
	corner: tuple[Viewpoint, int, Vector2 | None] | None = None


class SnagPlacement:
	"""Place local strokes using the anchor transform from the current store snapshot.

	The store replaces a snapshot when its data or transform changes. A weak reference retires
	the derived geometry at the same time, including on file change and undo.
	"""

	_kept: ClassVar[dict[int, tuple[ReferenceType[Snag], _World]]] = {}

	def __init__(self, snag: Snag) -> None:
		self._snag = snag
		key = id(snag)
		kept = self._kept.get(key)

		if kept is None:
			matrix = snag.anchor_matrix
			world = _World(ViewGeometry.matrix(matrix) if matrix is not None else Matrix.Identity(4))

			def release(_ref: ReferenceType[Snag]) -> None:
				SnagPlacement._kept.pop(key, None)

			kept = self._kept[key] = (ref(snag, release), world)

		self._world = kept[1]

	@property
	def painter(self) -> StrokePainter:
		"""GPU batches live only as long as this geometry and its projection."""

		return self._world.painter

	def strokes(self, view: int | None = None) -> Lines:
		"""World points and pixel width of each stroke in this view, or all views."""

		lines = self._world.lines

		if view not in lines:
			strokes = self._snag.strokes if view is None else self._snag.strokes_of(view)
			matrix = self._world.matrix
			lines[view] = [
				([matrix @ Vector(point) for point in stroke.points], stroke.thickness) for stroke in strokes
			]

		return lines[view]

	def samples(self, count: int) -> list[Vector]:
		"""Sample the first view without flattening every stroke on every orbit step."""

		lines = self.strokes(0)
		total = sum(len(points) for points, _ in lines)
		count = min(count, total)

		if count <= 0:
			return []

		step = (total - 1) / max(1, count - 1)
		samples: list[Vector] = []
		start = 0

		for points, _ in lines:
			while len(samples) < count and (i := round(len(samples) * step) - start) < len(points):
				samples.append(points[i])

			if len(samples) == count:
				break

			start += len(points)

		return samples

	def centre(self) -> Vector | None:
		"""The mean position of the first view's stroke points, used for the badge."""

		if self._world.centre is None:
			lines = self.strokes(0)
			count = sum(len(points) for points, _ in lines)

			if count:
				self._world.centre = sum((point for points, _ in lines for point in points), Vector()) / count

		return self._world.centre

	def corner(self, viewpoint: Viewpoint, view: int) -> Vector2 | None:
		"""Upper-right pixel of the projected drawing. The gizmo and label must use the same corner."""

		known = self._world.corner

		if known is not None and known[0] == viewpoint and known[1] == view:
			return known[2]

		geometry = ViewGeometry(viewpoint)
		corner = None

		for points, _ in self.strokes(view):
			for point in points:
				pixel = geometry.pixel(point)

				if pixel is not None:
					corner = pixel if corner is None else (max(corner[0], pixel[0]), max(corner[1], pixel[1]))

		self._world.corner = (viewpoint, view, corner)
		return corner
