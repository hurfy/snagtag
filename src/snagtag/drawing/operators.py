"""The Snag tool's operators: a stroke per drag; moving the view or Enter keeps the snag, Escape drops it."""

from typing import Any, ClassVar

import bpy
from bpy.props import FloatProperty, IntProperty, StringProperty
from mathutils import Vector

from ..core import HandStroke, Status, Viewpoint
from ..result import Result
from ..storage import SnagStore
from ..viewport import SnagOverlay, ViewpointReader
from ..viewport.painter import StrokePainter
from ..viewport.palette import StatusPalette
from .eraser import EraserBrush
from .pending import PendingSnag


class ViewportOperator:
	"""Reads the viewpoint of the viewport an operator runs in."""

	@staticmethod
	def in_viewport(context: bpy.types.Context) -> bool:
		return context.area is not None and context.area.type == "VIEW_3D" and context.region_data is not None

	@staticmethod
	def viewpoint(context: bpy.types.Context) -> Viewpoint:
		space: Any = context.space_data
		region = context.region
		view_layer = context.view_layer
		assert region is not None and view_layer is not None
		return ViewpointReader(space, region).read(view_layer)

	@staticmethod
	def hint(context: bpy.types.Context, text: str | None) -> None:
		if context.workspace is not None:
			context.workspace.status_text_set(text)


class SNAGTAG_OT_draw(ViewportOperator, bpy.types.Operator):
	"""Draw a stroke of the snag; strokes from one view make one snag, Enter names it, Escape drops it."""

	bl_idname = "snagtag.draw"
	bl_label = "Draw Snag Stroke"

	thickness: FloatProperty(  # type: ignore[valid-type]
		name="Thickness", description="Stroke width in pixels", default=3.0, min=1.0, max=20.0, subtype="PIXEL"
	)
	smoothing: FloatProperty(  # type: ignore[valid-type]
		name="Smoothing",
		description="Smooth the strokes while drawing, as Annotate does at 0.5",
		default=0.5,
		min=0.0,
		max=1.0,
		subtype="FACTOR",
	)

	_MOVES: ClassVar[set[str]] = {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE"}

	@classmethod
	def poll(cls, context: bpy.types.Context) -> bool:
		return cls.in_viewport(context) and context.scene is not None

	def invoke(self, context: bpy.types.Context, event: bpy.types.Event) -> Result:
		area = context.area
		region = context.region
		manager = context.window_manager
		assert area is not None and region is not None and manager is not None

		self._area = area
		self._region = region
		self._hand = HandStroke(self.smoothing)
		self._hand.move(self._pixel(event))

		space: Any = bpy.types.SpaceView3D
		self._handler = space.draw_handler_add(self._draw_line, (), "WINDOW", "POST_PIXEL")

		manager.modal_handler_add(self)
		return {"RUNNING_MODAL"}

	def modal(self, context: bpy.types.Context, event: bpy.types.Event) -> Result:
		self._area.tag_redraw()

		if event.type in self._MOVES:
			self._hand.move(self._pixel(event), steady=event.shift)
			return {"RUNNING_MODAL"}

		if event.type == "LEFTMOUSE" and event.value == "RELEASE":
			self._end()
			self._add(context)
			return {"FINISHED"}

		if event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
			self._end()
			return {"CANCELLED"}

		return {"RUNNING_MODAL"}

	def _add(self, context: bpy.types.Context) -> None:
		scene = context.scene
		assert scene is not None
		viewpoint = self.viewpoint(context)
		PendingSnag.add_stroke(scene, self._region.as_pointer(), viewpoint, self._hand.points, self.thickness)
		self.hint(context, PendingSnag.HINT if PendingSnag.active() else None)
		SnagOverlay.redraw()

	def _end(self) -> None:
		space: Any = bpy.types.SpaceView3D
		space.draw_handler_remove(self._handler, "WINDOW")
		self._area.tag_redraw()

	def _pixel(self, event: bpy.types.Event) -> tuple[float, float]:
		return (event.mouse_x - self._region.x, event.mouse_y - self._region.y)

	def _draw_line(self) -> None:
		if bpy.context.region != self._region:
			return

		line = [Vector((x, y, 0.0)) for x, y in self._hand.points]
		size = (self._region.width, self._region.height)
		StrokePainter().paint([(line, self.thickness)], StatusPalette.colour(Status.OPEN), size)


class SNAGTAG_OT_erase(ViewportOperator, bpy.types.Operator):
	"""Erase the strokes of the snag being drawn under the cursor while dragging."""

	bl_idname = "snagtag.erase"
	bl_label = "Erase Snag Strokes"

	radius: FloatProperty(  # type: ignore[valid-type]
		name="Radius", description="Eraser radius in pixels", default=25.0, min=1.0, max=200.0, subtype="PIXEL"
	)

	_MOVES: ClassVar[set[str]] = {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE"}

	@classmethod
	def poll(cls, context: bpy.types.Context) -> bool:
		return cls.in_viewport(context) and PendingSnag.active()

	def invoke(self, context: bpy.types.Context, event: bpy.types.Event) -> Result:
		area = context.area
		region = context.region
		window = context.window
		manager = context.window_manager
		assert area is not None and region is not None and window is not None and manager is not None

		self._area = area
		self._region = region
		self._window = window
		self._cursor = self._pixel(event)
		self._brush = EraserBrush()

		space: Any = bpy.types.SpaceView3D
		self._handler = space.draw_handler_add(self._draw_brush, (), "WINDOW", "POST_PIXEL")
		window.cursor_modal_set("ERASER")

		manager.modal_handler_add(self)
		self._erase(context)
		return {"RUNNING_MODAL"}

	def modal(self, context: bpy.types.Context, event: bpy.types.Event) -> Result:
		self._area.tag_redraw()

		if event.type in self._MOVES:
			self._cursor = self._pixel(event)
			self._erase(context)
			return {"RUNNING_MODAL"}

		if event.type in {"LEFTMOUSE", "ESC", "RIGHTMOUSE"} and event.value in {"RELEASE", "PRESS"}:
			space: Any = bpy.types.SpaceView3D
			space.draw_handler_remove(self._handler, "WINDOW")
			self._window.cursor_modal_restore()
			return {"FINISHED"}

		return {"RUNNING_MODAL"}

	def _erase(self, context: bpy.types.Context) -> None:
		PendingSnag.erase(self.viewpoint(context), (self._cursor.x, self._cursor.y), self.radius)

	def _pixel(self, event: bpy.types.Event) -> Vector:
		return Vector((event.mouse_x - self._region.x, event.mouse_y - self._region.y))

	def _draw_brush(self) -> None:
		if bpy.context.region == self._region:
			self._brush.paint(self._cursor, self.radius, (self._region.width, self._region.height))


class SNAGTAG_OT_undo_stroke(bpy.types.Operator):
	"""Take back the last stroke of the snag being drawn."""

	bl_idname = "snagtag.undo_stroke"
	bl_label = "Undo Snag Stroke"

	@classmethod
	def poll(cls, context: bpy.types.Context) -> bool:
		return PendingSnag.active()

	def execute(self, context: bpy.types.Context) -> Result:
		PendingSnag.undo_stroke()

		if context.area is not None:
			context.area.tag_redraw()

		return {"FINISHED"}


class SNAGTAG_OT_finish(ViewportOperator, bpy.types.Operator):
	"""Keep the snag being drawn, with the view of its first stroke, and ask its title."""

	bl_idname = "snagtag.finish"
	bl_label = "Finish Snag"

	@classmethod
	def poll(cls, context: bpy.types.Context) -> bool:
		return cls.in_viewport(context) and PendingSnag.active()

	def execute(self, context: bpy.types.Context) -> Result:
		snag = PendingSnag.keep()
		self.hint(context, None)

		if snag is None:
			return {"CANCELLED"}

		operators: Any = bpy.ops
		operators.snagtag.title("INVOKE_DEFAULT", snag=snag.number)
		return {"FINISHED"}


class SNAGTAG_OT_drop(ViewportOperator, bpy.types.Operator):
	"""Drop the snag being drawn with all its strokes."""

	bl_idname = "snagtag.drop"
	bl_label = "Drop Snag"

	@classmethod
	def poll(cls, context: bpy.types.Context) -> bool:
		return PendingSnag.active()

	def execute(self, context: bpy.types.Context) -> Result:
		PendingSnag.drop()
		self.hint(context, None)

		if context.area is not None:
			context.area.tag_redraw()

		return {"FINISHED"}


class SNAGTAG_OT_title(bpy.types.Operator):
	"""Name a snag just drawn; without a title it is kept as it is."""

	bl_idname = "snagtag.title"
	bl_label = "Snag Title"
	bl_options = {"INTERNAL", "UNDO"}  # noqa: RUF012 - fake-bpy-module declares it on instances

	snag: IntProperty(options={"HIDDEN", "SKIP_SAVE"})  # type: ignore[valid-type]
	title: StringProperty(name="Title", options={"SKIP_SAVE"})  # type: ignore[valid-type]

	def invoke(self, context: bpy.types.Context, event: bpy.types.Event) -> Result:
		manager: Any = context.window_manager
		result: Result = manager.invoke_props_dialog(self, title=f"Title of snag {self.snag}", confirm_text="Save")
		return result

	def draw(self, context: bpy.types.Context) -> None:
		layout = self.layout
		assert layout is not None
		layout.activate_init = True
		layout.prop(self, "title", text="")

	def execute(self, context: bpy.types.Context) -> Result:
		store = SnagStore()
		snag = store.load(self.snag)
		snag.title = self.title.strip()
		store.save(snag)
		return {"FINISHED"}


CLASSES = (
	SNAGTAG_OT_draw,
	SNAGTAG_OT_erase,
	SNAGTAG_OT_undo_stroke,
	SNAGTAG_OT_finish,
	SNAGTAG_OT_drop,
	SNAGTAG_OT_title,
)
