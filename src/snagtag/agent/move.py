"""The agent moving a snag when the scene changed under it: to another object, or to a point."""

from collections.abc import Sequence
from typing import Any

import bpy
from mathutils import Matrix, Vector

from ..core import Snag, SnagError, Stroke
from ..storage import SnagStore
from ..viewport.placement import SnagPlacement

type Target = str | Sequence[float]


class SnagMove:
	"""Moves the drawing of a snag and keeps it in the scene data.

	Parameters
	----------
	store : SnagStore
		Where the snag is written back.
	"""

	_HINT = "move_to takes an object name or a point (x, y, z)"

	def __init__(self, store: SnagStore) -> None:
		self._store = store

	def apply(self, snag: Snag, target: Target) -> str:
		"""Move ``snag`` to ``target`` and return what happened, as ``anchored to Wall`` or ``moved to (x, y, z)``.

		An object name anchors the drawing to that object where the drawing is; a point carries the centre of the
		drawing there with its viewpoint, and the snag keeps its anchor unless the anchor is gone.

		Raises
		------
		SnagError
			For a snag without drawing, an object not in the snag's scene or a target that is neither.
		"""

		if not snag.views or not snag.strokes:
			raise SnagError(f"{snag.name} has no drawing to move: it was made without one")

		scene = self._store.scene(snag.scene)
		placement = SnagPlacement(snag)
		world = placement.strokes()
		objects = self._live(scene, snag.objects)
		anchor: bpy.types.Object | None

		if isinstance(target, str):
			anchor = self._object(scene, target)
			objects = [anchor, *(obj for obj in objects if obj != anchor)]
			views = snag.views
			done = f"anchored to {anchor.name}"
		else:
			point = self._point(target)
			centre = placement.centre()
			assert centre is not None
			offset = point - centre
			world = [([position + offset for position in line], thickness) for line, thickness in world]
			anchor = None if snag.orphan or snag.anchor is None else self._object(scene, snag.anchor)
			views = [view.moved((offset.x, offset.y, offset.z)) for view in snag.views]
			done = f"moved to {self._text(point)}"

		to_local = anchor.matrix_world.inverted() if anchor is not None else Matrix.Identity(4)
		strokes = [
			Stroke(tuple(self._tuple(to_local @ point) for point in line), width, own.view)
			for (line, width), own in zip(world, snag.strokes, strict=True)
		]
		self._store.relocate(snag.number, views, strokes, anchor, objects)
		return done

	def _object(self, scene: bpy.types.Scene, name: str) -> bpy.types.Object:
		# fake-bpy-module 5.1 does not type SceneObjects as a collection
		objects: Any = scene.objects
		found: bpy.types.Object | None = objects.get(name)

		if found is None:
			raise SnagError(f"No object '{name}' in scene '{scene.name}': {self._HINT}")

		return found

	def _point(self, target: Sequence[float]) -> Vector:
		try:
			x, y, z = (float(value) for value in target)
		except (TypeError, ValueError):
			raise SnagError(f"{target!r} is not a place: {self._HINT}") from None

		return Vector((x, y, z))

	@staticmethod
	def _live(scene: bpy.types.Scene, names: list[str]) -> list[bpy.types.Object]:
		# fake-bpy-module 5.1 does not type SceneObjects as a collection
		objects: Any = scene.objects
		return [obj for obj in (objects.get(name) for name in names) if obj is not None]

	@staticmethod
	def _tuple(point: Vector) -> tuple[float, float, float]:
		return (point.x, point.y, point.z)

	@staticmethod
	def _text(point: Vector) -> str:
		return "(" + ", ".join(f"{round(value, 3) + 0.0:g}" for value in (point.x, point.y, point.z)) + ")"
