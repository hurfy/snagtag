"""The chat window of a snag over the viewport: open after drawing, from its badge or its label."""

from typing import Any, ClassVar

import bpy
from bpy.props import IntProperty
from mathutils import Vector

from ..core import SnagError, Status
from ..result import Result
from ..viewport import SNAGTAG_GGT_badges, ViewportSnags
from .session import ChatKey, ChatSession, KeyPress
from .window import ChatWindow


class SNAGTAG_OT_chat(bpy.types.Operator):
	"""Open the snag's chat: read its thread, write to it, close the snag"""

	bl_idname = "snagtag.chat"
	bl_label = "Snag Chat"
	bl_options = {"INTERNAL"}  # noqa: RUF012 - fake-bpy-module declares it on instances

	snag: IntProperty(  # type: ignore[valid-type]
		name="Snag",
		description="The snag to open; 0 for the one whose badge is under the mouse",
		options={"HIDDEN", "SKIP_SAVE"},
	)

	_SCROLL = 40.0
	_WHEEL: ClassVar[dict[str, float]] = {"WHEELUPMOUSE": 1.0, "WHEELDOWNMOUSE": -1.0}
	_CLICKS = frozenset({"LEFTMOUSE", "RIGHTMOUSE", "MIDDLEMOUSE"})
	_PASSING = frozenset({"MOUSEMOVE", "INBETWEEN_MOUSEMOVE", "TIMER", "TIMER_REPORT", "WINDOW_DEACTIVATE"})

	# The chat open in each viewport region, by the region's pointer: one at a time there
	_open: ClassVar[dict[int, "SNAGTAG_OT_chat"]] = {}
	_handler: ClassVar[Any] = None

	def __init__(self, *args: Any, **kwargs: Any) -> None:
		super().__init__(*args, **kwargs)
		self._session = ChatSession(0)
		self._region: Any = None
		self._pointed: Vector | None = None
		self._closed = False

	@classmethod
	def close_all(cls) -> None:
		"""Close every chat, as when another file opens or the add-on goes; their drafts go with them."""

		for chat in cls._open.values():
			chat._closed = True

		cls._open.clear()
		ChatSession.forget()

	@classmethod
	def register(cls) -> None:
		cls._handler = bpy.types.SpaceView3D.draw_handler_add(cls._paint, (), "WINDOW", "POST_PIXEL")

	@classmethod
	def unregister(cls) -> None:
		cls.close_all()

		if cls._handler is not None:
			bpy.types.SpaceView3D.draw_handler_remove(cls._handler, "WINDOW")
			cls._handler = None

	def invoke(self, context: bpy.types.Context, event: bpy.types.Event) -> Result:
		viewport = ViewportSnags(context)
		region = context.region

		if not self.snag and viewport.ready:
			pointed = viewport.badge_at(Vector((event.mouse_region_x, event.mouse_region_y)))
			self.snag = pointed.number if pointed else 0

		# A right click off the badges belongs to the active tool
		if not self.snag or region is None or region.type != "WINDOW":
			return {"CANCELLED", "PASS_THROUGH"}

		key = region.as_pointer()
		earlier = self._open.get(key)

		# A second chat in the same viewport takes the place of the first
		if earlier is not None:
			earlier._closed = True

		self._session = ChatSession(self.snag)
		self._region = region
		self._open[key] = self
		SNAGTAG_GGT_badges.hush(region, self.snag)
		region.tag_redraw()

		# fake-bpy-module 5.1 types the window manager as optional
		manager: Any = context.window_manager
		manager.modal_handler_add(self)
		return {"RUNNING_MODAL"}

	def modal(self, context: bpy.types.Context, event: bpy.types.Event) -> Result:
		if self._closed or not self._exists():
			return self._close()

		region = self._region
		pixel = Vector((event.mouse_x - region.x, event.mouse_y - region.y))
		window = self.window(context)

		if event.type in self._PASSING:
			self._point(window, pixel)
			return {"PASS_THROUGH"}

		if event.type in self._WHEEL:
			if not window.holds(pixel):
				return {"PASS_THROUGH"}

			self._session.scroll = max(0.0, self._session.scroll + self._WHEEL[event.type] * self._SCROLL)
			region.tag_redraw()
			return {"RUNNING_MODAL"}

		if event.type in self._CLICKS:
			return self._click(context, event, window, pixel)

		if event.value != "PRESS":
			return {"PASS_THROUGH"}

		return self._press(context, event)

	def window(self, context: bpy.types.Context) -> ChatWindow:
		"""The window as it stands now in the chat's region."""

		region, session = self._region, self._session
		snag = session.snag
		viewport = ViewportSnags(context)
		view = viewport.sight().view(snag) if viewport.ready else None
		size = (region.width, region.height)
		right = self._sidebar(context)
		return ChatWindow(
			snag, session.draft, viewport.scale, size, right, view, session.scroll, self._pointed, session.notice
		)

	@classmethod
	def _paint(cls) -> None:
		context = bpy.context
		region = context.region
		chat = cls._open.get(region.as_pointer()) if region is not None else None

		if chat is None or chat._closed:
			return

		try:
			chat.window(context).paint()
		except SnagError:
			# The snag is gone, by undo or from another place: the chat ends at the next event
			chat._closed = True

	def _click(self, context: bpy.types.Context, event: bpy.types.Event, window: ChatWindow, pixel: Vector) -> Result:
		if not window.holds(pixel):
			# A click elsewhere closes the chat and does what it does there
			if event.value == "PRESS":
				self._close()
				return {"FINISHED", "PASS_THROUGH"}

			return {"PASS_THROUGH"}

		button = window.button_at(pixel)

		if button is not None and event.type == "LEFTMOUSE" and event.value == "PRESS":
			return self._button(context, button.name)

		return {"RUNNING_MODAL"}

	def _press(self, context: bpy.types.Context, event: bpy.types.Event) -> Result:
		manager: Any = context.window_manager
		clipboard = manager.clipboard if event.type == "V" else ""
		press = KeyPress(event.type, event.unicode, event.ctrl, event.alt, event.shift, event.oskey)
		key = self._session.press(press, clipboard)

		if key is ChatKey.IGNORED:
			return {"PASS_THROUGH"}

		if key is ChatKey.DISMISS:
			return self._close()

		if key is ChatKey.SEND and self._session.send():
			bpy.ops.ed.undo_push(message="Snag Message")

		self._region.tag_redraw()
		return {"RUNNING_MODAL"}

	def _button(self, context: bpy.types.Context, name: str) -> Result:
		operators: Any = bpy.ops
		number = self._session.number

		if name == "dismiss":
			return self._close()

		if name == "send":
			if self._session.send():
				bpy.ops.ed.undo_push(message="Snag Message")

			self._region.tag_redraw()
			return {"RUNNING_MODAL"}

		if name == "delete":
			self._close()
			operators.snagtag.delete("INVOKE_DEFAULT", snag=number)
			return {"FINISHED"}

		if name in ("previous", "next"):
			snag = self._session.snag
			shown = ViewportSnags(context).sight().view(snag)
			step = -1 if name == "previous" else 1
			view = 0 if shown is None and step > 0 else ((shown or 0) + step) % len(snag.views)
			operators.snagtag.jump("INVOKE_DEFAULT", snag=number, view=view)
		elif self._session.answer(Status.CLOSED if name == "close" else Status.OPEN):
			bpy.ops.ed.undo_push(message="Snag Status")

		self._region.tag_redraw()
		return {"RUNNING_MODAL"}

	def _point(self, window: ChatWindow, pixel: Vector) -> None:
		"""Light the button under the pointer, and redraw when that changes."""

		button = window.button_at(pixel)
		was = window.button_at(self._pointed) if self._pointed is not None else None
		self._pointed = pixel

		if button != was:
			self._region.tag_redraw()

	def _close(self) -> Result:
		self._closed = True

		try:
			key = self._region.as_pointer()
			self._region.tag_redraw()
		except ReferenceError:
			return {"FINISHED"}

		if self._open.get(key) is self:
			del self._open[key]

		return {"FINISHED"}

	def _exists(self) -> bool:
		"""Tell whether the region and the snag are still there."""

		try:
			self._region.as_pointer()
			self._session.snag
		except (ReferenceError, SnagError):
			return False

		return True

	def _sidebar(self, context: bpy.types.Context) -> float:
		"""Pixels on the right the sidebar covers: the viewport runs under it when regions overlap."""

		preferences = context.preferences
		area = context.area

		if area is None or preferences is None or not preferences.system.use_region_overlap:
			return 0.0

		sidebar = next((region for region in area.regions if region.type == "UI"), None)
		return float(sidebar.width) if sidebar is not None and sidebar.width > 1 else 0.0
