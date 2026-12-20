"""The Snagtag panel in the Scene tab: the snags listed by status, their threads and the user's answers."""

from typing import Any

import bpy
from bpy.props import IntProperty, PointerProperty

from .data import SnagPanelData
from .operators import CLASSES as OPERATORS
from .rows import SnagFilter, SnagRow
from .ui import CLASSES as UI
from .ui import SnagListInput

__all__ = ["SnagFilter", "SnagPanelData", "SnagRow", "register", "unregister"]

_CLASSES = (SnagPanelData, *OPERATORS, *UI)


def _get_row(scene: Any) -> int:
	index: int = scene.snagtag_panel.active_index
	return index


def _set_row(scene: Any, index: int) -> None:
	scene.snagtag_panel.active_index = index


def register() -> None:
	"""Add the panel, its operators and its state in each scene."""

	for cls in _CLASSES:
		bpy.utils.register_class(cls)

	# fake-bpy-module 5.1 does not let a class take new properties
	scene: Any = bpy.types.Scene
	scene.snagtag_panel = PointerProperty(type=SnagPanelData)

	# UIList resolves the active property's RNA path on every click. A nested owner
	# makes Blender search thousands of saved Local View references before the jump.
	scene.snagtag_row = IntProperty(
		name="Snag", description="Click a snag to go to it", options=set(), get=_get_row, set=_set_row
	)
	SnagListInput.register()


def unregister() -> None:
	"""Undo ``register``."""

	SnagListInput.unregister()

	# fake-bpy-module 5.1 does not let a class take new properties
	scene: Any = bpy.types.Scene
	del scene.snagtag_row
	del scene.snagtag_panel

	for cls in reversed(_CLASSES):
		bpy.utils.unregister_class(cls)
