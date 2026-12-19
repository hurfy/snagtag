"""The chat window of a snag over the viewport: open after drawing, from its badge or its label."""

from datetime import date
from typing import Any, ClassVar

import bpy
from bpy.props import IntProperty
from mathutils import Vector

from ..core import SnagError
from ..result import Result
from ..viewport import SNAGTAG_GGT_badges, ViewportSnags
from .session import ChatKey, ChatSession, KeyPress
from .window import ChatWindow


class SNAGTAG_OT_chat(bpy.types.Operator):
	"""Open the snag's chat: read the thread and reply"""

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
	_CLICKS = frozenset({"LEFTMOUSE", "RIGHTMOUSE"})
	_PASSING = frozenset({
		"MOUSEMOVE",
		"INBETWEEN_MOUSEMOVE",
		"MIDDLEMOUSE",
		"TIMER",
		"TIMER_REPORT",
		"WINDOW_DEACTIVATE",
	})

	# The chat open in each viewport region, by the region's pointer: one at a time there
	_open: ClassVar[dict[int, "SNAGTAG_OT_chat"]] = {}
	_handler: ClassVar[Any] = None
	_dismissal: ClassVar[tuple[int, int, int] | None] = None

	def __init__(self, *args: Any, **kwargs: Any) -> None:
		super().__init__(*args, **kwargs)
		self._session = ChatSession(0)
		self._region: Any = None
		self._pointed: Vector | None = None
		self._layout: ChatWindow | None = None
		self._key: tuple[Any, ...] = ()
		self._closed = False

	@classmethod
	def close_all(cls) -> None:
		"""Close every chat, as when another file opens or the add-on goes; their drafts go with them."""

		for chat in cls._open.values():
			chat._closed = True

		cls._open.clear()
		cls._dismissal = None

		if bpy.app.timers.is_registered(cls._expire_dismissal):
			bpy.app.timers.unregister(cls._expire_dismissal)

		ChatSession.forget()

	@staticmethod
	def _expire_dismissal() -> None:
		SNAGTAG_OT_chat._dismissal = None

	@classmethod
	def take_dismissal(cls, region: bpy.types.Region, event: bpy.types.Event) -> bool:
		"""Identify a press passed from the chat to the brush in this event dispatch."""

		press, cls._dismissal = cls._dismissal, None
		return press == (region.as_pointer(), event.mouse_x, event.mouse_y)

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
		scene: Any = context.scene
		if scene is not None:
			scene.snagtag_panel.follow(scene.snagtag.snags, self.snag)
		SNAGTAG_GGT_badges.hush(region, self.snag)
		region.tag_redraw()

		# fake-bpy-module 5.1 types the window manager as optional
		manager: Any = context.window_manager
		manager.modal_handler_add(self)
		return {"RUNNING_MODAL"}

	def modal(self, context: bpy.types.Context, event: bpy.types.Event) -> Result:
		if self._closed or not self._exists():
			return self._close()

		if event.type in self._PASSING and event.type != "MOUSEMOVE":
			return {"PASS_THROUGH"}

		region = self._region
		pixel = Vector((event.mouse_x - region.x, event.mouse_y - region.y))

		# Pointer motion only needs hit boxes from the last draw, even while the view is moving.
		if event.type == "MOUSEMOVE":
			self._point(self._layout or self.window(context), pixel)
			return {"PASS_THROUGH"}

		if event.type in self._WHEEL:
			window = self.window(context)
			if not window.holds(pixel):
				return {"PASS_THROUGH"}

			step = self._WHEEL[event.type] * self._SCROLL * window.scale
			self._session.scroll = max(0.0, min(window.content - window.thread, window.scroll + step))
			if self._session.scroll != window.scroll:
				region.tag_redraw()
			return {"RUNNING_MODAL"}

		if event.type in self._CLICKS:
			return self._click(context, event, self.window(context), pixel)

		if event.value != "PRESS":
			return {"PASS_THROUGH"}

		return self._press(context, event)

	def window(self, context: bpy.types.Context) -> ChatWindow:
		"""The window as it stands now in the chat's region."""

		region, session = self._region, self._session
		snag = session.snag
		viewport = ViewportSnags(context)
		view = viewport.sight().view(snag) if len(snag.views) > 1 and viewport.ready else None
		size = (region.width, region.height)
		scale = viewport.scale
		right, max_height = self._sidebar(context, scale)
		draft = session.draft
		# The layout keeps the snapshot alive, so another snag cannot reuse its id.
		key = (id(snag), size, right, max_height, scale, view, draft.text, draft.caret, session.notice, date.today())
		if self._layout is None or self._key != key or session.scroll != self._layout.scroll:
			self._layout = ChatWindow(
				snag,
				draft,
				scale,
				size,
				right,
				view,
				session.scroll,
				self._pointed,
				session.notice,
				max_height=max_height,
			)
			self._key = key
			session.scroll = self._layout.scroll
		self._layout.pointed = self._pointed
		return self._layout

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
			if event.value != "PRESS":
				return {"PASS_THROUGH"}

			self._close()

			# While a modal chat is open Blender can skip the gizmo and forward a badge
			# click straight to the brush. Resolve the visible target before passing it on.
			if context.region == self._region and SNAGTAG_OT_chat._activate_badge(context, event, pixel):
				return {"FINISHED"}

			if event.type == "LEFTMOUSE":
				SNAGTAG_OT_chat._dismissal = (self._region.as_pointer(), event.mouse_x, event.mouse_y)

				if not bpy.app.timers.is_registered(SNAGTAG_OT_chat._expire_dismissal):
					bpy.app.timers.register(SNAGTAG_OT_chat._expire_dismissal)

			return {"FINISHED", "PASS_THROUGH"}

		button = window.button_at(pixel)

		if event.type == "LEFTMOUSE" and event.value == "PRESS":
			if button is not None:
				return self._button(context, button.name)

			caret = window.caret_at(pixel)

			if caret is not None:
				self._session.draft.caret = caret
				self._region.tag_redraw()

		return {"RUNNING_MODAL"}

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

	def _press(self, context: bpy.types.Context, event: bpy.types.Event) -> Result:
		if event.type in ("UP_ARROW", "DOWN_ARROW") and not (event.ctrl or event.alt or event.oskey):
			self._session.draft.caret = self.window(context).vertical(-1 if event.type == "UP_ARROW" else 1)
			self._region.tag_redraw()
			return {"RUNNING_MODAL"}

		manager: Any = context.window_manager
		clipboard = manager.clipboard if event.type == "V" and (event.ctrl or event.oskey) else ""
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

		if name in ("previous", "next"):
			snag = self._session.snag
			shown = ViewportSnags(context).sight().view(snag)
			step = -1 if name == "previous" else 1
			view = 0 if shown is None and step > 0 else ((shown or 0) + step) % len(snag.views)
			operators.snagtag.jump("INVOKE_DEFAULT", snag=number, view=view)

		self._region.tag_redraw()
		return {"RUNNING_MODAL"}

	def _point(self, window: ChatWindow, pixel: Vector) -> None:
		"""Light the button under the pointer, and redraw when that changes."""

		button = window.button_at(pixel)
		was = window.button_at(self._pointed)
		self._pointed = pixel

		if button is not was:
			self._region.tag_redraw()

	def _close(self) -> Result:
		self._closed = True
		self._layout = None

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

	def _sidebar(self, context: bpy.types.Context, scale: float) -> tuple[float, float | None]:
		"""Right inset and optional height limit where the sidebar overlaps the viewport."""

		preferences = context.preferences
		area = context.area
		if area is None or preferences is None or not preferences.system.use_region_overlap:
			return 0.0, None

		sidebar = next((region for region in area.regions if region.type == "UI"), None)
		if sidebar is None or sidebar.width <= 1 or sidebar.alignment != "RIGHT":
			return 0.0, None

		# Our tab normally ends after six rows and the action bar. Reserve its controls and
		# both margins up front, so growing a draft or thread never shifts the chat sideways.
		if getattr(sidebar, "active_panel_category", "") == "Snagtag" and not getattr(sidebar, "search_filter", ""):
			space = sidebar.y + sidebar.height - self._region.y - (360 + 32) * scale
			if space >= 260 * scale:
				return 0.0, space

		return float(sidebar.width), None
