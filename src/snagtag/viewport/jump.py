"""The view moving smoothly to a snag's viewpoint, into or out of Local View on the way."""

import time
from collections.abc import Generator
from contextlib import contextmanager
from functools import partial
from typing import Any

import bpy
from bpy.props import IntProperty
from mathutils import Quaternion

from ..core import Perspective, ViewPose, ViewTween
from ..result import Result
from ..storage import SnagStore
from .reader import ViewpointReader


class LocalViewSwitch:
	"""Isolates objects in a viewport's Local View, or leaves it, without moving the view.

	Parameters
	----------
	context : bpy.types.Context
		A context in the viewport's main region.
	"""

	def __init__(self, context: bpy.types.Context) -> None:
		self._context = context
		# fake-bpy-module 5.1 types the space as its base class
		self._space: Any = context.space_data
		view_layer = context.view_layer
		assert view_layer is not None
		self._layer = view_layer

		# fake-bpy-module 5.1 does not type LayerObjects as a collection
		self._objects: Any = view_layer.objects

	def isolated(self) -> set[str]:
		"""Return the names of the objects isolated now, empty outside Local View."""

		return set(ViewpointReader.isolated(self._space, self._layer))

	def switch(self, names: tuple[str, ...]) -> None:
		"""Isolate the objects ``names`` that are still there, or leave Local View when there are none."""

		current = self.isolated()
		wanted = set(names)

		if wanted == current and bool(wanted) == bool(self._space.local_view):
			return

		# Visibility and Local View membership are different flags. A hidden object can
		# still belong to Local View. Restore that flag without unhiding or selecting it.
		objects = {obj.name: obj for obj in self._objects} if wanted else {}
		wanted.intersection_update(objects)

		if self._space.local_view and wanted:
			self._update_members(objects, current, wanted)
			return

		if not self._space.local_view and not wanted:
			return

		mover = ViewMover(self._context)
		pose = mover.pose()

		with self._instant_views():
			if self._space.local_view:
				bpy.ops.view3d.localview(frame_selected=False)
			elif wanted:
				# Blender needs a selection to enter Local View. Seed it with a single
				# visible member and update the rest directly, preserving the selection.
				seed = next((objects[n] for n in names if n in objects and objects[n].visible_get()), None)

				if seed is not None:
					self._isolate(seed)
					ViewpointReader.forget()

					if self._space.local_view:
						self._update_members(objects, self.isolated(), wanted)

		ViewpointReader.forget()
		mover.place(pose)

	def _update_members(self, objects: dict[str, Any], current: set[str], wanted: set[str]) -> None:
		for name in wanted - current:
			objects[name].local_view_set(self._space, True)

		for name in current - wanted:
			if name in objects:
				objects[name].local_view_set(self._space, False)

		ViewpointReader.forget()

	def _isolate(self, seed: Any) -> None:
		selected = [obj for obj in self._objects if obj.select_get()]
		active = self._objects.active

		for obj in selected:
			obj.select_set(False)

		try:
			seed.select_set(True)
			bpy.ops.view3d.localview(frame_selected=False)
		finally:
			seed.select_set(False)

			for obj in selected:
				obj.select_set(True)

			self._objects.active = active

	@contextmanager
	def _instant_views(self) -> Generator[None]:
		"""Turn the smooth view off for a moment: Local View restores its view at once and the preferences stay."""

		preferences = self._context.preferences
		assert preferences is not None
		smooth = preferences.view.smooth_view
		dirty = preferences.is_dirty
		preferences.view.smooth_view = 0

		try:
			yield
		finally:
			preferences.view.smooth_view = smooth
			preferences.is_dirty = dirty


class ViewMover:
	"""Sets the pose of a viewport.

	Parameters
	----------
	context : bpy.types.Context
		A context in the viewport's main region.
	"""

	def __init__(self, context: bpy.types.Context) -> None:
		# fake-bpy-module 5.1 types the region data and space as their base classes
		self._space: Any = context.space_data
		self._view: Any = context.region_data

	def pose(self) -> ViewPose:
		"""Return the pose of the viewport now."""

		location = self._view.view_location
		rotation = self._view.view_rotation
		return ViewPose(
			(location.x, location.y, location.z),
			(rotation.w, rotation.x, rotation.y, rotation.z),
			self._view.view_distance,
			self._space.lens,
		)

	def place(self, pose: ViewPose) -> None:
		"""Put the viewport at ``pose``."""

		self._view.view_location = pose.location
		self._view.view_rotation = Quaternion(pose.rotation)
		self._view.view_distance = pose.distance
		self._space.lens = pose.lens


class ViewportJump:
	"""Moves the largest 3D viewport of a window to a snag, once the property update that asked for it is over.

	A property update runs without a viewport in its context, and a modal operator cannot start from it.
	"""

	@classmethod
	def schedule(cls, window: bpy.types.Window | None, number: int, area: bpy.types.Area | None = None) -> None:
		"""Move a viewport of ``window`` to snag ``number`` right after this update."""

		if window is not None:
			preferred = area.as_pointer() if area is not None and area.type == "VIEW_3D" else 0
			bpy.app.timers.register(partial(cls._jump, window, number, preferred), first_interval=0.0)

	@staticmethod
	def _jump(window: bpy.types.Window, number: int, preferred: int) -> None:
		screen = window.screen
		areas = [area for area in screen.areas if area.type == "VIEW_3D"] if screen else []

		if not areas:
			return

		area = max(areas, key=lambda area: (area.as_pointer() == preferred, area.width * area.height))
		region = next(region for region in area.regions if region.type == "WINDOW")
		# fake-bpy-module 5.1 does not know the add-on's operators
		ops: Any = bpy.ops

		with bpy.context.temp_override(window=window, area=area, region=region):
			ops.snagtag.jump("INVOKE_DEFAULT", snag=number)


class SNAGTAG_OT_jump(bpy.types.Operator):
	"""Move the view to the snag's viewpoint, with its Local View"""

	bl_idname = "snagtag.jump"
	bl_label = "Go to Snag"
	bl_options = {"INTERNAL"}  # noqa: RUF012 - fake-bpy-module declares it on instances

	snag: IntProperty(name="Snag", options={"HIDDEN", "SKIP_SAVE"})  # type: ignore[valid-type]
	view: IntProperty(name="View", description="The snag's view, from 0", options={"HIDDEN", "SKIP_SAVE"})  # type: ignore[valid-type]

	_FRAME = 1.0 / 60.0

	def __init__(self, *args: Any, **kwargs: Any) -> None:
		super().__init__(*args, **kwargs)
		self._tween: ViewTween | None = None
		self._started = 0.0
		self._seconds = 0.0
		self._timer: Any = None

	@classmethod
	def poll(cls, context: bpy.types.Context) -> bool:
		return context.area is not None and context.area.type == "VIEW_3D" and context.region_data is not None

	def invoke(self, context: bpy.types.Context, event: bpy.types.Event) -> Result:
		snag = SnagStore().preview(self.snag)

		if not snag.views:
			self.report({"WARNING"}, f"Snag {snag.number} has no viewpoint")
			return {"CANCELLED"}

		viewpoint = snag.views[min(self.view, len(snag.views) - 1)]
		LocalViewSwitch(context).switch(viewpoint.local_view)

		# The sidebar's Open Chat and Delete actions must follow the clicked badge.
		scene: Any = context.scene

		if scene is not None:
			scene.snagtag_panel.follow(scene.snagtag.snags, snag.number)

		# fake-bpy-module 5.1 types the region data as its base class
		view: Any = context.region_data

		if viewpoint.perspective is Perspective.CAMERA:
			view.view_perspective = "CAMERA"
			return {"FINISHED"}

		view.view_perspective = viewpoint.perspective.upper()

		mover = ViewMover(context)
		preferences = context.preferences
		self._seconds = preferences.view.smooth_view / 1000.0 if preferences else 0.0

		if self._seconds <= 0.0:
			mover.place(viewpoint.pose)
			return {"FINISHED"}

		self._tween = ViewTween(mover.pose(), viewpoint.pose)
		self._started = time.monotonic()

		# fake-bpy-module 5.1 types the window manager as optional
		manager: Any = context.window_manager
		self._timer = manager.event_timer_add(self._FRAME, window=context.window)
		manager.modal_handler_add(self)
		return {"RUNNING_MODAL"}

	def modal(self, context: bpy.types.Context, event: bpy.types.Event) -> Result:
		if event.type != "TIMER" or self._tween is None:
			return {"PASS_THROUGH"}

		progress = (time.monotonic() - self._started) / self._seconds
		ViewMover(context).place(self._tween.at(progress))

		if context.area is not None:
			context.area.tag_redraw()

		if progress < 1.0:
			return {"PASS_THROUGH"}

		# fake-bpy-module 5.1 types the window manager as optional
		manager: Any = context.window_manager
		manager.event_timer_remove(self._timer)
		return {"FINISHED"}
