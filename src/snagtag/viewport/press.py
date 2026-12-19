"""Route a viewport press that closed the chat to a badge or the active tool."""

from typing import Any, ClassVar

import bpy
from mathutils import Vector

from ..result import Result
from .snags import ViewportSnags


class ViewportPress:
	"""Blender can pass a press from a modal chat directly to the brush, skipping the badge gizmo."""

	_dismissal: ClassVar[tuple[int, int, int] | None] = None

	@classmethod
	def after_chat(
		cls, context: bpy.types.Context, region: bpy.types.Region, event: bpy.types.Event, pixel: Vector
	) -> Result:
		"""Act on the badge under the pointer or leave the press to the tool."""

		if context.region == region and cls._activate_badge(context, event, pixel):
			return {"FINISHED"}

		if event.type == "LEFTMOUSE":
			cls._dismissal = (region.as_pointer(), event.mouse_x, event.mouse_y)

			# A different tool may consume the press. Expire it before the next click.
			if not bpy.app.timers.is_registered(cls._expire):
				bpy.app.timers.register(cls._expire)

		return {"FINISHED", "PASS_THROUGH"}

	@classmethod
	def take_dismissal(cls, region: bpy.types.Region, event: bpy.types.Event) -> bool:
		"""Let the brush distinguish a dismissal from a deliberate dot."""

		press, cls._dismissal = cls._dismissal, None
		return press == (region.as_pointer(), event.mouse_x, event.mouse_y)

	@classmethod
	def clear(cls) -> None:
		"""Forget a pending press on file change or extension shutdown."""

		if bpy.app.timers.is_registered(cls._expire):
			bpy.app.timers.unregister(cls._expire)

		cls._expire()

	@staticmethod
	def _expire() -> None:
		ViewportPress._dismissal = None

	@staticmethod
	def _activate_badge(context: bpy.types.Context, event: bpy.types.Event, pixel: Vector) -> bool:
		region = context.region

		if region is None or not (0 <= pixel.x < region.width and 0 <= pixel.y < region.height):
			return False

		if event.shift or event.ctrl or event.alt or event.oskey:
			return False

		viewport = ViewportSnags(context)
		target = viewport.badge_at(pixel) if viewport.ready else None

		if target is None:
			return False

		operators: Any = bpy.ops

		if event.type == "LEFTMOUSE":
			operators.snagtag.jump("INVOKE_DEFAULT", snag=target.number, view=0)
		else:
			operators.snagtag.chat("INVOKE_DEFAULT", snag=target.number)

		return True
