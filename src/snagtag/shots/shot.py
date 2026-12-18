"""A snag's viewpoint drawn off screen with its strokes, for the agent to look at."""

import math
from types import TracebackType
from typing import Any, cast

import bpy
import gpu
from mathutils import Matrix, Vector

from ..core import PngImage, ShotPath, Snag, SnagError
from ..core.view import Viewpoint
from ..viewport.geometry import ViewGeometry
from ..viewport.painter import StrokePainter
from ..viewport.palette import StatusPalette
from ..viewport.placement import SnagPlacement


class LocalViewIsolation:
	"""Shows only a snag's isolated objects while its shot is drawn, then puts back what the user sees.

	A viewport in Local View gets its isolated objects swapped; outside Local View the other objects are hidden in
	the view layer for the moment of the draw.

	Parameters
	----------
	space : bpy.types.SpaceView3D
		The viewport the shot is drawn with.
	view_layer : bpy.types.ViewLayer
		The view layer drawn.
	isolated : tuple of str
		Names of the snag's isolated objects; empty shows every object.
	"""

	def __init__(self, space: bpy.types.SpaceView3D, view_layer: bpy.types.ViewLayer, isolated: tuple[str, ...]):
		self._space = space
		self._view_layer = view_layer
		self._isolated = set(isolated)
		self._local: dict[bpy.types.Object, bool] = {}
		self._hidden: dict[bpy.types.Object, bool] = {}

	def __enter__(self) -> None:
		# fake-bpy-module 5.1 does not type LayerObjects as a collection
		layer_objects: Any = self._view_layer.objects
		objects: list[bpy.types.Object] = list(layer_objects)

		if self._space.local_view:
			self._local = {obj: obj.local_view_get(self._space) for obj in objects}

			for obj in objects:
				obj.local_view_set(self._space, self._shows(obj))

		elif self._isolated:
			self._hidden = {obj: obj.hide_get(view_layer=self._view_layer) for obj in objects}

			for obj in objects:
				if not self._shows(obj):
					obj.hide_set(True, view_layer=self._view_layer)

		self._view_layer.update()

	def __exit__(
		self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None
	) -> None:
		for obj, state in self._local.items():
			obj.local_view_set(self._space, state)

		for obj, state in self._hidden.items():
			obj.hide_set(state, view_layer=self._view_layer)

		self._view_layer.update()

	def _shows(self, obj: bpy.types.Object) -> bool:
		return not self._isolated or obj.name in self._isolated


class SnagShot:
	"""Draws a snag's viewpoint off screen with its strokes and saves it beside the .blend; the user's view stays."""

	def take(self, snag: Snag, orbit: float = 0.0, view: int = 1) -> str:
		"""Draw view ``view`` of ``snag``, from 1, turned by ``orbit`` degrees around its drawing; return the PNG path.

		Raises
		------
		SnagError
			In an unsaved file, for a snag made without drawing, a view it does not have, or without a 3D viewport.
		"""

		if not snag.views:
			raise SnagError(f"{snag.name} has no drawing to show: it was made without a viewpoint")

		if not 1 <= view <= len(snag.views):
			count = len(snag.views)
			raise SnagError(f"{snag.name} has {count} view{'s' if count > 1 else ''}: pass view= from 1 to {count}")

		path = ShotPath.for_snag(bpy.data.filepath, snag.name, orbit, view)
		viewpoint = snag.views[view - 1]
		placement = SnagPlacement(snag)
		strokes = placement.strokes(view - 1)
		points = [point for line, _ in strokes for point in line]
		centre = sum(points, Vector()) / len(points) if points else Vector(viewpoint.location)
		geometry = ViewGeometry(viewpoint, self._turned(viewpoint, centre, orbit))
		pixels = self._draw(snag, viewpoint, geometry, strokes)

		width, height = viewpoint.size
		PngImage(width, height, pixels).write(path)
		return str(path)

	def _draw(
		self, snag: Snag, viewpoint: Viewpoint, geometry: ViewGeometry, strokes: list[tuple[list[Vector], float]]
	) -> bytes:
		scene = self._scene(snag.scene)
		view_layer = bpy.context.view_layer

		if view_layer is None or scene != bpy.context.scene:
			# fake-bpy-module 5.1 does not type ViewLayers as a collection
			layers: Any = scene.view_layers
			view_layer = layers[0]

		space, region = self._viewport()

		if bpy.app.background:
			gpu.init()  # type: ignore[attr-defined]

		width, height = viewpoint.size
		# fake-bpy-module 5.1 types GPUOffScreen without its size arguments
		offscreen_type: Any = gpu.types.GPUOffScreen
		offscreen = offscreen_type(width, height)

		try:
			with LocalViewIsolation(space, view_layer, viewpoint.local_view):
				offscreen.draw_view3d(
					scene,
					view_layer,
					space,
					region,
					geometry.view_matrix,
					geometry.window_matrix,
					do_color_management=True,
				)

			# fake-bpy-module 5.1 does not type these as context managers
			bound = cast(Any, offscreen.bind())
			view_stack = cast(Any, gpu.matrix.push_pop())
			projection_stack = cast(Any, gpu.matrix.push_pop_projection())

			with bound, view_stack, projection_stack:
				gpu.matrix.load_matrix(geometry.view_matrix)
				gpu.matrix.load_projection_matrix(geometry.window_matrix)
				StrokePainter().paint(strokes, StatusPalette.colour(snag.status), viewpoint.size)

			pixels: Any = offscreen.texture_color.read()
			return bytes(pixels)

		finally:
			offscreen.free()

	@staticmethod
	def _turned(viewpoint: Viewpoint, centre: Vector, orbit: float) -> Matrix:
		view = ViewGeometry.matrix(viewpoint.view_matrix)

		if not orbit:
			return view

		there = Matrix.Translation((centre.x, centre.y, centre.z))
		turn = there @ Matrix.Rotation(math.radians(orbit), 4, "Z") @ there.inverted()
		turned: Matrix = view @ turn.inverted()
		return turned

	@staticmethod
	def _scene(name: str) -> bpy.types.Scene:
		# fake-bpy-module 5.1 does not type BlendDataScenes as a collection
		scenes: Any = bpy.data.scenes
		scene: bpy.types.Scene = scenes[name]
		return scene

	@staticmethod
	def _viewport() -> tuple[bpy.types.SpaceView3D, bpy.types.Region]:
		manager = bpy.context.window_manager
		windows: Any = manager.windows if manager else []
		screens: Any = bpy.data.screens
		candidates = [window.screen for window in windows] + list(screens)

		for screen in candidates:
			for area in screen.areas:
				if area.type == "VIEW_3D":
					region = next(region for region in area.regions if region.type == "WINDOW")
					return area.spaces.active, region

		raise SnagError("No 3D viewport to draw the shot with: open one in any window and call show() again")
