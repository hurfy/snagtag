"""The surfaces a view shows, met along rays: what strokes lie on and what hides them."""

from collections.abc import Iterable
from typing import Any

import bpy
from mathutils import Matrix, Vector

from .bounds import MeshBounds

type Hit = tuple[Vector, bpy.types.Object]
type _Target = tuple[bpy.types.Object, Matrix, Matrix, Matrix]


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
	_INDEX_THRESHOLD = 128

	def __init__(self, scene: bpy.types.Scene, depsgraph: bpy.types.Depsgraph, isolated: Iterable[str]) -> None:
		self._scene = scene
		self._depsgraph = depsgraph
		self._isolated = set(isolated)
		objects: Any = bpy.data.objects
		self._use_index = len(objects) >= self._INDEX_THRESHOLD
		self._bounds: MeshBounds | None = None
		self._targets: dict[bpy.types.Object, _Target | None] = {}

	def hit(self, origin: Vector, direction: Vector, distance: float = FAR) -> Hit | None:
		"""Return where the ray first meets a shown surface within ``distance``, and the object of the surface."""

		if self._use_index:
			bounds = MeshBounds.for_layer(self._depsgraph)

			if bounds is not None:
				return self._nearest(bounds, origin, direction, distance)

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

	def _nearest(self, bounds: MeshBounds, origin: Vector, direction: Vector, distance: float) -> Hit | None:
		"""Ask Blender for exact mesh intersections, comparing distances back in world space."""

		if bounds is not self._bounds:
			self._bounds = bounds
			self._targets.clear()

		result = None

		for near, obj in bounds.candidates(origin, direction, distance):
			if near > distance:
				break

			if obj not in self._targets:
				self._targets[obj] = self._target(obj)

			target = self._targets[obj]

			if target is None:
				continue

			mesh, world, inverse, linear = target
			found, point, _, _ = mesh.ray_cast(inverse @ origin, (linear @ direction).normalized())

			if found:
				location = world @ point
				depth = (location - origin).dot(direction)

				if 0 <= depth <= distance:
					result = location, obj
					distance = depth

		return result

	def _target(self, obj: bpy.types.Object) -> _Target | None:
		"""Check visibility and invert the transform once for neighbouring points of a stroke."""

		if not self._shown(obj):
			return None

		mesh = obj.evaluated_get(self._depsgraph)
		world = mesh.matrix_world.copy()

		try:
			inverse = world.inverted()
		except ValueError:
			return None

		return mesh, world, inverse, inverse.to_3x3()

	def _shown(self, obj: bpy.types.Object) -> bool:
		if not obj.visible_get() or obj.display_type in self._OUTLINES:
			return False

		return not self._isolated or obj.name in self._isolated
