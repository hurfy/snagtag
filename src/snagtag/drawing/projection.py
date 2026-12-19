"""Lines drawn on the screen put onto the scene surfaces under them."""

from collections.abc import Sequence

import bpy
from mathutils import Vector

from ..core import Viewpoint
from ..core.view import Vector2
from ..viewport.geometry import ViewGeometry
from ..viewport.surfaces import Hit, SeenSurfaces


class SurfaceProjector:
	"""Puts a line of a viewpoint into the scene, flat and facing the view, at the nearest surface it touches.

	The whole line lies at the depth of the nearest surface point under it, so a ring around a post stays at the post
	instead of sinking to the floor behind, and a dot lies on the surface it was put on. A line off every surface lies
	at the depth of the 3D cursor, falling back to the view centre when the cursor is behind the near plane.
	Rays pass through objects that ``SeenSurfaces`` excludes.

	Parameters
	----------
	scene : bpy.types.Scene
		The scene drawn in; its 3D cursor gives the depth of strokes in the air.
	viewpoint : Viewpoint
		The view the pixels belong to.
	"""

	def __init__(self, scene: bpy.types.Scene, viewpoint: Viewpoint) -> None:
		self._surfaces = SeenSurfaces(scene, bpy.context.evaluated_depsgraph_get(), viewpoint.local_view)
		self._geometry = ViewGeometry(viewpoint)
		self._forward = self._geometry.forward
		self._cursor = scene.cursor.location.copy()
		self._focus = Vector(viewpoint.location)

	def project_line(self, pixels: Sequence[Vector2]) -> list[tuple[Vector, bpy.types.Object | None]]:
		"""Return the scene point of each pixel and the object under it, None off every surface."""

		rays = [self._geometry.ray(pixel) for pixel in pixels]
		hits: list[Hit | None] = [self._surfaces.hit(origin, direction) for origin, direction in rays]
		depths = [hit[0].dot(self._forward) for hit in hits if hit is not None]
		depth = min(depths) if depths else self._cursor.dot(self._forward)

		if not depths and rays:
			near = rays[0][0].dot(self._forward)

			if depth <= near:
				depth = max(self._focus.dot(self._forward), near + 0.01)

		return [
			(self._at_depth(origin, direction, depth), None if hit is None else hit[1])
			for hit, (origin, direction) in zip(hits, rays, strict=True)
		]

	def _at_depth(self, origin: Vector, direction: Vector, depth: float) -> Vector:
		"""The point of the ray as far along the view as ``depth``."""

		return origin + direction * ((depth - origin.dot(self._forward)) / direction.dot(self._forward))
