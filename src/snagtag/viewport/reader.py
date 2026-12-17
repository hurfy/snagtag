"""The viewpoint of a live 3D viewport, as a snag keeps it."""

from typing import Any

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
		if not self._space.local_view:
			return ()

		# fake-bpy-module 5.1 does not type LayerObjects as a collection
		objects: Any = view_layer.objects
		return tuple(obj.name for obj in objects if obj.local_view_get(self._space))
