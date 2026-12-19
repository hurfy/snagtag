"""The 3D viewport: its viewpoint, the geometry of its rays and the snags drawn over it."""

from typing import Any

import bpy
from bpy.props import BoolProperty

from .card import BadgeCard, CardLine
from .cover import CoverMemory
from .gizmos import CLASSES as GIZMOS
from .gizmos import SNAGTAG_GGT_badges
from .jump import LocalViewSwitch, SNAGTAG_OT_jump, ViewMover, ViewportJump
from .overlay import SnagOverlay
from .reader import ViewpointReader
from .snags import ViewportSnags
from .ui import Canvas

__all__ = [
	"SNAGTAG_GGT_badges",
	"BadgeCard",
	"CardLine",
	"LocalViewSwitch",
	"SnagOverlay",
	"ViewMover",
	"ViewpointReader",
	"ViewportJump",
	"ViewportSnags",
	"register",
	"unregister",
]

_CLASSES = (SNAGTAG_OT_jump, *GIZMOS)


def _redraw(_screen: Any, _context: bpy.types.Context) -> None:
	SnagOverlay.redraw()


def _overlay_toggle(panel: bpy.types.Panel, context: bpy.types.Context) -> None:
	"""The Snags switch in the Overlays popover, under Annotations."""

	layout = panel.layout
	# fake-bpy-module 5.1 types the space as its base class
	space: Any = context.space_data

	if layout is None or context.screen is None:
		return

	column = layout.column()
	column.active = space.overlay.show_overlays
	column.prop(context.screen, "snagtag_show")


def register() -> None:
	"""Show the snags over the viewports, with their switch in Overlays, their gizmos and the jump to a snag."""

	# Overlays and the 3D view space are no IDs: their new properties would be read-only, the screen is one
	bpy.types.Screen.snagtag_show = BoolProperty(  # type: ignore[attr-defined]
		name="Snags",
		description="Show the snags: their drawing at their viewpoint, a badge from anywhere else",
		default=True,
		update=_redraw,
	)

	for cls in _CLASSES:
		bpy.utils.register_class(cls)

	bpy.types.VIEW3D_PT_overlay_guides.append(_overlay_toggle)
	CoverMemory.register()
	SnagOverlay.register()


def unregister() -> None:
	"""Undo ``register``."""

	SnagOverlay.unregister()
	Canvas.release()
	CoverMemory.unregister()
	bpy.types.VIEW3D_PT_overlay_guides.remove(_overlay_toggle)

	for cls in reversed(_CLASSES):
		bpy.utils.unregister_class(cls)

	del bpy.types.Screen.snagtag_show  # type: ignore[attr-defined]
