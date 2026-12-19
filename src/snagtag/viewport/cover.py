"""Snags the scene hides from a view: the badges of drawings behind a model would only crowd the viewport."""

from dataclasses import dataclass, field
from typing import ClassVar

import bpy
from bpy.app.handlers import persistent
from mathutils import Vector

from ..core import Snag, Stroke, Viewpoint
from ..core.view import Matrix4
from .bounds import MeshBounds
from .geometry import ViewGeometry
from .placement import SnagPlacement
from .reader import ViewpointReader
from .surfaces import SeenSurfaces


class SnagCover:
	"""Tells whether the surfaces a view shows hide a snag's drawing from it.

	The drawing is hidden when each of a few points spread along its strokes is behind the eye or behind a surface
	that stands in front of it by more than a few pixels: the strokes lie on a surface themselves, and a model may
	have moved a little since they were drawn.

	Parameters
	----------
	scene : bpy.types.Scene
		The scene whose surfaces may hide the drawing.
	depsgraph : bpy.types.Depsgraph
		Its evaluated state.
	view : Viewpoint
		Where the drawing is looked at from, with the objects it isolates in Local View.
	"""

	_SAMPLES = 5
	_SLACK_PIXELS = 10.0

	def __init__(self, scene: bpy.types.Scene, depsgraph: bpy.types.Depsgraph, view: Viewpoint) -> None:
		self._geometry = ViewGeometry(view)
		self._surfaces = SeenSurfaces(scene, depsgraph, view.local_view)

	def covered(self, snag: Snag) -> bool:
		"""Tell whether no sampled point of the snag's drawing is in sight."""

		points = SnagPlacement(snag).samples(self._SAMPLES)
		return bool(points) and not any(self._in_sight(point) for point in points)

	def _in_sight(self, point: Vector) -> bool:
		pixel = self._geometry.pixel(point)

		if pixel is None:
			return False

		origin, direction = self._geometry.ray(pixel)
		reach = (point - origin).dot(direction) - self._SLACK_PIXELS * self._geometry.pixel_size(point)
		return reach <= 0.0 or self._surfaces.hit(origin, direction, reach) is None


class CoverMemory:
	"""Keeps which snags the scene hides from each viewport until its view, the scene or the snag changes.

	Every redraw asks about every badge; a still viewport casts no rays again.
	"""

	_MOST_REGIONS = 64
	_regions: ClassVar[dict[int, "_Remembered"]] = {}

	@classmethod
	def register(cls) -> None:
		"""Start forgetting on every change of the scene and of its frame."""

		for handlers in _CHANGES:
			handlers.append(_scene_changed)

	@classmethod
	def unregister(cls) -> None:
		"""Undo ``register`` and forget every viewport."""

		for handlers in _CHANGES:
			if _scene_changed in handlers:
				handlers.remove(_scene_changed)

		cls.forget()

	@classmethod
	def forget(cls) -> None:
		"""Make every viewport look again: the scene changed."""

		cls._regions.clear()
		ViewpointReader.forget()
		MeshBounds.for_layer.cache_clear()

	@classmethod
	def covered(
		cls,
		region: bpy.types.Region,
		view: Viewpoint,
		scene: bpy.types.Scene,
		depsgraph: bpy.types.Depsgraph,
		snag: Snag,
	) -> bool:
		"""Tell whether the scene hides the snag's drawing from the viewport ``region`` looking from ``view``."""

		key = (view, scene.as_pointer(), depsgraph.as_pointer())
		pointer = region.as_pointer()
		remembered = cls._regions.get(pointer)

		if remembered is None or remembered.key != key:
			if len(cls._regions) >= cls._MOST_REGIONS:
				cls._regions.clear()

			remembered = cls._regions[pointer] = _Remembered(key, SnagCover(scene, depsgraph, view))

		return remembered.covered(snag)


@dataclass
class _Remembered:
	"""The answers for one viewport while its view and the scene stay."""

	key: object
	cover: SnagCover
	snags: dict[int, tuple[list[Stroke], Matrix4 | None, bool]] = field(default_factory=dict)

	def covered(self, snag: Snag) -> bool:
		known = self.snags.get(snag.number)

		if known is not None and known[0] == snag.strokes and known[1] == snag.anchor_matrix:
			return known[2]

		hidden = self.cover.covered(snag)
		self.snags[snag.number] = (snag.strokes, snag.anchor_matrix, hidden)
		return hidden


_CHANGES = (
	bpy.app.handlers.depsgraph_update_post,
	bpy.app.handlers.frame_change_post,
	bpy.app.handlers.load_pre,
	bpy.app.handlers.undo_pre,
	bpy.app.handlers.redo_pre,
)


@persistent
def _scene_changed(*_args: object) -> None:
	CoverMemory.forget()
