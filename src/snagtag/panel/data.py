"""The panel's own state in the scene: the list filter, the chosen row and the message being written."""

from typing import Any

import bpy
from bpy.props import EnumProperty, IntProperty, StringProperty

from ..core import Author, Entry, SnagError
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

	store = SnagStore()
	snag = store.load(snags[panel.active_index].number)

	try:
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

	if 0 <= panel.active_index < len(snags):
		ViewportJump.schedule(context.window, snags[panel.active_index].number)


class SnagPanelData(bpy.types.PropertyGroup):
	"""The Snagtag panel of a scene."""

	filter: EnumProperty(  # type: ignore[valid-type]
		name="Show", description="Which snags the list shows", items=SnagFilter.items(), default=SnagFilter.ACTIVE
	)
	# Not animatable: the right-click menu of a row offers the snag's answers, not keyframes and drivers
	active_index: IntProperty(  # type: ignore[valid-type]
		name="Snag", description="Click a snag to go to it", options=set(), update=_jump_to_row
	)
	draft: StringProperty(  # type: ignore[valid-type]
		name="Message", description="Your message to the chosen snag: Enter sends it", update=_send_draft
	)
