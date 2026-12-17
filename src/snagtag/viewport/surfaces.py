"""The surfaces a view shows, met along rays: what strokes lie on and what hides them."""

from collections.abc import Iterable

import bpy
from mathutils import Vector

type Hit = tuple[Vector, bpy.types.Object]


class SeenSurfaces:
	"""Finds the first surface a view shows along a ray.

	Rays pass through the objects the view does not show as surfaces: hidden ones, those drawn as wire or bounds,
	and in Local View those it does not isolate.

	Parameters
	----------
	scene : bpy.types.Scene
		The scene the rays go through.
	depsgraph : bpy.types.Depsgraph
		Its evaluated state, which the rays meet.
	isolated : iterable of str
		The names of the objects Local View isolates; none outside Local View.
	"""

	FAR = 1.70141e38
	_STEP = 1e-4
	_MOST_HITS = 64
	_OUTLINES = frozenset(("WIRE", "BOUNDS"))

	def __init__(self, scene: bpy.types.Scene, depsgraph: bpy.types.Depsgraph, isolated: Iterable[str]) -> None:
		self._scene = scene
		self._depsgraph = depsgraph
		self._isolated = set(isolated)

	def hit(self, origin: Vector, direction: Vector, distance: float = FAR) -> Hit | None:
		"""Return where the ray first meets a shown surface within ``distance``, and the object of the surface."""

		start = origin

		for _ in range(self._MOST_HITS):
			left = distance - (start - origin).dot(direction)

			if left <= 0.0:
				return None

			hit, location, _normal, _index, obj, _matrix = self._scene.ray_cast(
				self._depsgraph, start, direction, distance=left
			)

			if not hit or obj is None:
				return None

			found = obj.original or obj

			if self._shown(found):
				return location, found

			start = location + direction * self._STEP

		return None

	def _shown(self, obj: bpy.types.Object) -> bool:
		if not obj.visible_get() or obj.display_type in self._OUTLINES:
			return False

		return not self._isolated or obj.name in self._isolated
