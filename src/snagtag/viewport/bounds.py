"""Cull distant meshes before casting the many rays of a freehand stroke."""

from functools import lru_cache
from typing import Any

import bpy
import numpy as np
from mathutils import Vector


class MeshBounds:
	"""World bounds of the meshes in one evaluated view layer, shared by drawing and badges.

	Blender owns the triangle acceleration structures. This index only finds which of them
	a ray could reach. For instances and other surface types keep Blender's scene query.
	"""

	def __init__(self, objects: list[bpy.types.Object], boxes: list[list[tuple[float, float]]]) -> None:
		self.objects = objects
		# Three contiguous rows of coordinates. Pad the slabs so a grazing ray or a flat
		# plane cannot be rejected because of single-precision matrix arithmetic.
		low, high = np.asarray(boxes).T.copy()
		padding = 1e-5 + 1e-6 * np.maximum(np.abs(low), np.abs(high))
		self._low, self._high = low - padding, high + padding

	@staticmethod
	@lru_cache(maxsize=2)
	def for_layer(depsgraph: bpy.types.Depsgraph) -> "MeshBounds | None":
		objects: list[bpy.types.Object] = []
		boxes: list[list[tuple[float, float]]] = []
		instances: Any = depsgraph.object_instances

		for instance in instances:
			obj = instance.object

			if not instance.show_self or obj.type in {"EMPTY", "CAMERA", "LIGHT", "SPEAKER", "ARMATURE", "LATTICE"}:
				continue

			if instance.is_instance or obj.type != "MESH":
				return None

			if not obj.data.polygons:
				continue

			world = obj.matrix_world
			corners = [world @ Vector(corner) for corner in obj.bound_box]
			boxes.append([(min(axis), max(axis)) for axis in zip(*corners, strict=True)])
			objects.append(obj.original)

		return MeshBounds(objects, boxes) if objects else None

	def candidates(self, origin: Vector, direction: Vector, distance: float) -> list[tuple[float, bpy.types.Object]]:
		"""Intersect the ray with all three slabs and visit nearby boxes first."""

		start = np.asarray((origin.x, origin.y, origin.z))[:, None]
		reciprocal = np.asarray([1.0 / v if v else 1e30 for v in (direction.x, direction.y, direction.z)])[:, None]
		a = (self._low - start) * reciprocal
		b = (self._high - start) * reciprocal
		near = np.minimum(a, b).max(axis=0)
		far = np.maximum(a, b).min(axis=0)
		hits = np.flatnonzero((far >= 0) & (near <= far) & (near <= distance))
		return [(float(near[i]), self.objects[i]) for i in hits[np.argsort(near[hits])]]
