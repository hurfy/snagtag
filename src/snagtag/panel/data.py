"""The panel's own state in the scene: the list filter, the chosen row and the message being written."""

from typing import Any

import bpy
from bpy.props import BoolProperty, EnumProperty, IntProperty, StringProperty

from ..core import Author, Entry, SnagError, Status
from ..storage import SnagStore
from ..viewport import ViewportJump
from .rows import SnagFilter


def _send_draft(panel: "SnagPanelData", context: bpy.types.Context) -> None:
	"""Enter in the message field sends the message to the chosen snag's thread."""

	scene = context.scene
	# fake-bpy-module 5.1 does not know the add-on's scene properties
	snags: Any = scene.snagtag.snags if scene else []  # type: ignore[attr-defined]
	message = panel.draft.strip()

	if not message or not 0 <= panel.active_index < len(snags):
		return

	if not SnagFilter(panel.filter, panel.query).shows(snags[panel.active_index]):
		return

	store = SnagStore()

	try:
		snag = store.load(snags[panel.active_index].number)
		snag.change(Author.USER, Entry.now(), None, message)
	except SnagError:
		return

	store.save(snag)
	# Written as an item, the field empties without sending again
	panel["draft"] = ""


def _jump_to_row(panel: "SnagPanelData", context: bpy.types.Context) -> None:
	scene = context.scene
	# fake-bpy-module 5.1 does not know the add-on's scene properties
	snags: Any = scene.snagtag.snags if scene else []  # type: ignore[attr-defined]

	panel["history"] = False
	if 0 <= panel.active_index < len(snags) and SnagFilter(panel.filter, panel.query).shows(snags[panel.active_index]):
		ViewportJump.schedule(context.window, snags[panel.active_index].number, context.area)


def _filter_changed(panel: "SnagPanelData", context: bpy.types.Context) -> None:
	"""Move selection to a visible row without animating the view as the user types."""

	scene: Any = context.scene
	if scene is not None:
		panel.select_visible(scene.snagtag.snags)


class SnagPanelData(bpy.types.PropertyGroup):
	"""The Snagtag panel of a scene."""

	filter: EnumProperty(  # type: ignore[valid-type]
		name="Show",
		description="Which snags the list shows",
		items=SnagFilter.items(),
		default=SnagFilter.ACTIVE,
		options=set(),
		update=_filter_changed,
	)
	query: StringProperty(  # type: ignore[valid-type]
		name="Search",
		description="Find a snag by number or by text anywhere in its thread",
		options={"TEXTEDIT_UPDATE", "SKIP_SAVE"},
		update=_filter_changed,
	)
	history: BoolProperty(  # type: ignore[valid-type]
		name="Earlier messages", description="Expand or collapse earlier thread entries", options={"SKIP_SAVE"}
	)
	# Not animatable: the right-click menu of a row offers the snag's answers, not keyframes and drivers
	active_index: IntProperty(  # type: ignore[valid-type]
		name="Snag", description="Click a snag to go to it", options=set(), update=_jump_to_row
	)
	draft: StringProperty(  # type: ignore[valid-type]
		name="Message", description="Your message to the chosen snag: Enter sends it", update=_send_draft
	)

	def select_visible(self, snags: Any) -> None:
		"""Keep the selection and its actions in sync with the current filter."""

		self["active_index"] = SnagFilter(self.filter, self.query).nearest(snags, self.active_index)
		self["history"] = False

	def status_changed(self, snags: Any, number: int, previous: Status) -> None:
		"""Keep an archive reply in view instead of silently switching to a different conversation."""

		if not 0 <= self.active_index < len(snags) or snags[self.active_index].number != number:
			return
		if previous is Status.CLOSED and self.filter == SnagFilter.ARCHIVE:
			self.filter = SnagFilter.ACTIVE
		elif not SnagFilter(self.filter, self.query).shows(snags[self.active_index]):
			self.select_visible(snags)

	def follow(self, snags: Any, number: int) -> None:
		"""Select the opened chat or badge when it matches the filter, without scheduling another jump."""

		for i, item in enumerate(snags):
			if item.number == number:
				if self.active_index != i and SnagFilter(self.filter, self.query).shows(item):
					self["active_index"] = i
					self["history"] = False
				break
