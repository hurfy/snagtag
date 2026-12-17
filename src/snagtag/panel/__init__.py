"""The Snagtag panel in the Scene tab: the snags listed by status, their threads and the user's answers."""

from typing import Any

import bpy
from bpy.props import PointerProperty

from .data import SnagPanelData
from .operators import CLASSES as OPERATORS
from .rows import SnagFilter, SnagRow
from .sheet import CLASSES as SHEET
from .ui import CLASSES as UI
from .ui import SnagListInput

__all__ = ["SnagFilter", "SnagPanelData", "SnagRow", "register", "unregister"]

_CLASSES = (SnagPanelData, *OPERATORS, *SHEET, *UI)


def register() -> None:
	"""Add the panel, its operators and its state in each scene."""

	for cls in _CLASSES:
		bpy.utils.register_class(cls)

	# fake-bpy-module 5.1 does not let a class take new properties
	scene: Any = bpy.types.Scene
	scene.snagtag_panel = PointerProperty(type=SnagPanelData)
	SnagListInput.register()


def unregister() -> None:
	"""Undo ``register``."""

	SnagListInput.unregister()

	# fake-bpy-module 5.1 does not let a class take new properties
	scene: Any = bpy.types.Scene
	del scene.snagtag_panel

	for cls in reversed(_CLASSES):
		bpy.utils.unregister_class(cls)
