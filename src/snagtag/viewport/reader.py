"""The viewpoint of a live 3D viewport, as a snag keeps it."""

from typing import Any, ClassVar

import bpy

from ..core import Perspective, Viewpoint
from .geometry import ViewGeometry


class ViewpointReader:
	"""Reads where a viewport looks from, what it shows and its size.

	Parameters
	----------
	space : bpy.types.SpaceView3D
		The viewport's space; gives the lens and Local View.
	region : bpy.types.Region
		Its WINDOW region; gives the size and the view.
	"""

	_local: ClassVar[dict[tuple[int, int, int], tuple[str, ...]]] = {}

	@classmethod
	def forget(cls) -> None:
		"""Scene changes can alter membership or rename an isolated object."""

		cls._local.clear()

	def __init__(self, space: bpy.types.SpaceView3D, region: bpy.types.Region) -> None:
		self._space = space
		self._region = region

	def read(self, view_layer: bpy.types.ViewLayer) -> Viewpoint:
		"""Return the viewpoint now; ``view_layer`` lists the objects that may be isolated in Local View."""

		view: Any = self._region.data
		location = view.view_location
		rotation = view.view_rotation

		return Viewpoint(
			perspective=Perspective(view.view_perspective.lower()),
			location=(location.x, location.y, location.z),
			rotation=(rotation.w, rotation.x, rotation.y, rotation.z),
			distance=view.view_distance,
			lens=self._space.lens,
			view_matrix=ViewGeometry.values(view.view_matrix),
			window_matrix=ViewGeometry.values(view.window_matrix),
			size=(self._region.width, self._region.height),
			local_view=self._isolated(view_layer),
		)

	def _isolated(self, view_layer: bpy.types.ViewLayer) -> tuple[str, ...]:
		return self.isolated(self._space, view_layer)

	@classmethod
	def isolated(cls, space: bpy.types.SpaceView3D, view_layer: bpy.types.ViewLayer) -> tuple[str, ...]:
		"""Share Local View membership between display, drawing and navigation."""

		local = space.local_view

		if not local:
			return ()

		# Orbiting changes the camera, not which objects are isolated. Share the tuple
		# between the overlay, the two gizmo groups and the tool, without keeping RNA alive.
		key = (space.as_pointer(), local.as_pointer(), view_layer.as_pointer())

		if key not in cls._local:
			if len(cls._local) >= 32:
				cls.forget()

			objects: Any = view_layer.objects
			cls._local[key] = tuple(obj.name for obj in objects if obj.local_view_get(space))

		return cls._local[key]
