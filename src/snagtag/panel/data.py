"""The panel's own state in the scene: the list filter, the chosen row and the message being written."""

from typing import Any

import bpy
from bpy.props import EnumProperty, IntProperty, StringProperty

from ..viewport import ViewportJump
from .rows import SnagFilter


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
	draft: StringProperty(name="Message", description="Your answer in the thread of the chosen snag")  # type: ignore[valid-type]
