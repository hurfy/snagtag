"""The viewpoint a snag was drawn from and its strokes, as plain data."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

type Vector2 = tuple[float, float]
type Vector3 = tuple[float, float, float]
type Quaternion = tuple[float, float, float, float]
type Matrix4 = tuple[float, ...]


class Perspective(StrEnum):
	"""How the viewport projects: as Blender's ``RegionView3D.view_perspective``, lower case."""

	PERSP = "persp"
	ORTHO = "ortho"
	CAMERA = "camera"


@dataclass(frozen=True)
class Viewpoint:
	"""The view a snag was drawn from.

	Attributes
	----------
	perspective : Perspective
		Perspective, orthographic or through the scene camera.
	location : tuple of float
		The point the view orbits around, world coordinates.
	rotation : tuple of float
		The view rotation, quaternion ``w, x, y, z``.
	distance : float
		From the orbit point to the eye.
	lens : float
		The viewport lens in millimetres.
	view_matrix, window_matrix : tuple of float
		World to view and view to clip space, 16 numbers row by row, as the viewport drew them.
	size : tuple of int
		Width and height of the viewport in pixels.
	local_view : tuple of str
		Names of the objects isolated in Local View, empty outside it.
	"""

	_TOLERANCE = 1e-4

	perspective: Perspective
	location: Vector3
	rotation: Quaternion
	distance: float
	lens: float
	view_matrix: Matrix4
	window_matrix: Matrix4
	size: tuple[int, int]
	local_view: tuple[str, ...] = ()

	def matches(self, other: Viewpoint) -> bool:
		"""Tell whether ``other`` shows the scene as this viewpoint does, whatever the viewport size."""

		if self.perspective is not other.perspective or set(self.local_view) != set(other.local_view):
			return False

		if self.perspective is Perspective.CAMERA:
			return self._close(self.view_matrix, other.view_matrix, self._TOLERANCE)

		turn = abs(sum(a * b for a, b in zip(self.rotation, other.rotation, strict=True)))
		reach = self._TOLERANCE * max(1.0, self.distance)

		return (
			turn > 1.0 - self._TOLERANCE**2
			and self._close(self.location, other.location, reach)
			and math.isclose(self.distance, other.distance, rel_tol=self._TOLERANCE)
			and math.isclose(self.lens, other.lens, rel_tol=self._TOLERANCE)
		)

	def to_dict(self) -> dict[str, Any]:
		"""Return the viewpoint as plain JSON data."""

		return {
			"perspective": str(self.perspective),
			"location": list(self.location),
			"rotation": list(self.rotation),
			"distance": self.distance,
			"lens": self.lens,
			"view_matrix": list(self.view_matrix),
			"window_matrix": list(self.window_matrix),
			"size": list(self.size),
			"local_view": list(self.local_view),
		}

	@classmethod
	def from_dict(cls, data: dict[str, Any]) -> Viewpoint:
		"""Build a viewpoint from ``to_dict`` data."""

		x, y, z = data["location"]
		w, i, j, k = data["rotation"]
		width, height = data["size"]

		return cls(
			perspective=Perspective(data["perspective"]),
			location=(x, y, z),
			rotation=(w, i, j, k),
			distance=data["distance"],
			lens=data["lens"],
			view_matrix=tuple(data["view_matrix"]),
			window_matrix=tuple(data["window_matrix"]),
			size=(width, height),
			local_view=tuple(data["local_view"]),
		)

	@staticmethod
	def _close(a: tuple[float, ...], b: tuple[float, ...], tolerance: float) -> bool:
		return all(abs(x - y) <= tolerance for x, y in zip(a, b, strict=True))


@dataclass(frozen=True)
class Stroke:
	"""One freehand line of a snag.

	Attributes
	----------
	points : tuple of tuple of float
		The line, in the local coordinates of the snag's anchor, or world coordinates without one.
	thickness : float
		Line width in pixels.
	"""

	points: tuple[Vector3, ...]
	thickness: float

	def to_dict(self) -> dict[str, Any]:
		"""Return the stroke as plain JSON data."""

		return {"thickness": self.thickness, "points": [list(point) for point in self.points]}

	@classmethod
	def from_dict(cls, data: dict[str, Any]) -> Stroke:
		"""Build a stroke from ``to_dict`` data."""

		return cls(tuple((x, y, z) for x, y, z in data["points"]), data["thickness"])
