"""The viewpoint a snag was drawn from and its strokes, as plain data."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from enum import StrEnum
from functools import lru_cache
from typing import Any

type Vector2 = tuple[float, float]
type Vector3 = tuple[float, float, float]
type Quaternion = tuple[float, float, float, float]
type Matrix4 = tuple[float, ...]


@lru_cache(maxsize=16)
def isolated_names(names: tuple[str, ...]) -> frozenset[str]:
	"""Reuse membership tests across the badges sharing one Local View."""

	return frozenset(names)


class Perspective(StrEnum):
	"""How the viewport projects: as Blender's ``RegionView3D.view_perspective``, lower case."""

	PERSP = "persp"
	ORTHO = "ortho"
	CAMERA = "camera"


@dataclass(frozen=True)
class ViewPose:
	"""What a viewport's view is made of while it moves.

	Attributes
	----------
	location : tuple of float
		The point the view orbits around.
	rotation : tuple of float
		The view rotation, quaternion ``w, x, y, z``.
	distance : float
		From the orbit point to the eye.
	lens : float
		The viewport lens in millimetres.
	"""

	location: Vector3
	rotation: Quaternion
	distance: float
	lens: float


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

		if self.perspective is not other.perspective:
			return False

		if self.perspective is Perspective.CAMERA:
			return self._close(self.view_matrix, other.view_matrix, self._TOLERANCE) and self._same_isolation(other)

		# Blender keeps the turn in single precision, a little off unit length: compare the directions only.
		dot = sum(a * b for a, b in zip(self.rotation, other.rotation, strict=True))
		lengths = math.sqrt(sum(a * a for a in self.rotation) * sum(b * b for b in other.rotation))
		turn = abs(dot) / lengths if lengths else 0.0
		reach = self._TOLERANCE * max(1.0, self.distance)

		return (
			turn > 1.0 - self._TOLERANCE**2
			and self._close(self.location, other.location, reach)
			and math.isclose(self.distance, other.distance, rel_tol=self._TOLERANCE)
			and math.isclose(self.lens, other.lens, rel_tol=self._TOLERANCE)
			and self._same_isolation(other)
		)

	def _same_isolation(self, other: Viewpoint) -> bool:
		return self.local_view == other.local_view or isolated_names(self.local_view) == isolated_names(
			other.local_view
		)

	@property
	def pose(self) -> ViewPose:
		"""The orbit point, rotation, distance and lens of the view."""

		return ViewPose(self.location, self.rotation, self.distance, self.lens)

	def moved(self, offset: Vector3) -> Viewpoint:
		"""Return the viewpoint carried by ``offset`` in world coordinates, as it would see the scene moved by it."""

		dx, dy, dz = offset
		x, y, z = self.location
		matrix = list(self.view_matrix)

		for row in range(4):
			start = row * 4
			matrix[start + 3] -= matrix[start] * dx + matrix[start + 1] * dy + matrix[start + 2] * dz

		return replace(self, location=(x + dx, y + dy, z + dz), view_matrix=tuple(matrix))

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
	view : int
		The snag's view it was drawn from, counted from 0.
	"""

	points: tuple[Vector3, ...]
	thickness: float
	view: int = 0

	def to_dict(self) -> dict[str, Any]:
		"""Return the stroke as plain JSON data."""

		return {"thickness": self.thickness, "view": self.view, "points": [list(point) for point in self.points]}

	@classmethod
	def from_dict(cls, data: dict[str, Any]) -> Stroke:
		"""Build a stroke from ``to_dict`` data."""

		return cls(tuple((x, y, z) for x, y, z in data["points"]), data["thickness"], data.get("view", 0))
