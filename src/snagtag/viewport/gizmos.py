"""Where the pointer meets the snags in the viewport: badges to click, labels to double-click.

The overlay draws the badges and labels; these gizmos only find them under the pointer, show the title of a
badge under it and run the operator. Gizmos take the click before the active tool does.
"""

from collections.abc import Generator, Sequence
from contextlib import contextmanager
from itertools import zip_longest
from typing import Any, ClassVar

import blf
import bpy
import gpu
from mathutils import Matrix, Vector

from ..core import Snag
from .snags import LabelBox, ViewportSnags

type Place = Vector | LabelBox


@contextmanager
def _pixel_space(region: bpy.types.Region) -> Generator[None]:
	"""Draw in region pixels from a 3D gizmo's draw, which runs with the view's matrices."""

	to_pixels = Matrix((
		(2.0 / region.width, 0, 0, -1.0),
		(0, 2.0 / region.height, 0, -1.0),
		(0, 0, 1.0, 0),
		(0, 0, 0, 1.0),
	))
	# fake-bpy-module 5.1 misses the context managers of the matrix stacks
	matrices: Any = gpu.matrix

	with matrices.push_pop(), matrices.push_pop_projection():
		gpu.matrix.load_matrix(Matrix.Identity(4))
		gpu.matrix.load_projection_matrix(to_pixels)
		yield


class SNAGTAG_GT_badge(bpy.types.Gizmo):
	"""A snag's badge under the pointer: shows the title, a click goes to the snag."""

	bl_idname = "SNAGTAG_GT_badge"
	__slots__ = ("centre", "number", "radius", "title")

	_GAP = 6.0
	_TEXT = (1.0, 1.0, 1.0, 1.0)

	def setup(self) -> None:
		self.centre = Vector((0.0, 0.0))
		self.radius = 0.0
		self.number = 0
		self.title = ""

	def draw(self, context: bpy.types.Context) -> None:
		if not self.is_highlight or not self.title or context.region is None:
			return

		viewport = ViewportSnags(context)
		font = viewport.font()

		with _pixel_space(context.region):
			blf.enable(font, blf.SHADOW)
			blf.shadow(font, 3, 0.0, 0.0, 0.0, 0.9)
			blf.color(font, *self._TEXT)
			height = blf.dimensions(font, self.title)[1]
			blf.position(
				font, self.centre.x + self.radius + self._GAP * viewport.scale, self.centre.y - height / 2.0, 0
			)
			blf.draw(font, self.title)
			blf.disable(font, blf.SHADOW)

	def draw_select(self, context: bpy.types.Context, select_id: int | None = None) -> None:
		pass

	def test_select(self, context: bpy.types.Context, location: Sequence[int] | None) -> int:
		return 0 if location is not None and (Vector(location) - self.centre).length <= self.radius else -1


class SNAGTAG_GT_label(bpy.types.Gizmo):
	"""A snag's label under the pointer: a double click edits the title."""

	bl_idname = "SNAGTAG_GT_label"
	__slots__ = ("box", "number", "title")

	def setup(self) -> None:
		self.box = LabelBox(0.0, 0.0, 0.0, 0.0)
		self.number = 0
		self.title = ""

	def draw(self, context: bpy.types.Context) -> None:
		pass

	def draw_select(self, context: bpy.types.Context, select_id: int | None = None) -> None:
		pass

	def test_select(self, context: bpy.types.Context, location: Sequence[int] | None) -> int:
		return 0 if location is not None and self.box.holds(Vector(location)) else -1


class _SnagGizmos(bpy.types.GizmoGroup):
	"""One gizmo per snag badge or label the viewport shows; spare gizmos hide until more show."""

	bl_space_type = "VIEW_3D"
	bl_region_type = "WINDOW"
	bl_options = {"3D", "PERSISTENT"}  # noqa: RUF012 - fake-bpy-module declares it on instances

	_GIZMO: ClassVar[str]

	@classmethod
	def poll(cls, context: bpy.types.Context) -> bool:
		return ViewportSnags(context).ready

	def setup(self, context: bpy.types.Context) -> None:
		pass

	def draw_prepare(self, context: bpy.types.Context) -> None:
		viewport = ViewportSnags(context)
		targets = self._targets(viewport) if viewport.ready else []
		# fake-bpy-module 5.1 does not type the gizmo collection's new method
		gizmos: Any = self.gizmos

		while len(gizmos) < len(targets):
			gizmos.new(self._GIZMO)

		for gizmo, target in zip_longest(list(gizmos), targets):
			gizmo.hide = target is None

			if target is not None:
				self._aim(gizmo, *target)

	def _targets(self, viewport: ViewportSnags) -> list[tuple[Snag, Place]]:
		raise NotImplementedError

	def _aim(self, gizmo: Any, snag: Snag, place: Place) -> None:
		raise NotImplementedError


class SNAGTAG_GGT_badges(_SnagGizmos):
	"""The badges of the snags whose viewpoint the viewport is away from."""

	bl_idname = "SNAGTAG_GGT_badges"
	bl_label = "Snag Badges"

	_GIZMO = SNAGTAG_GT_badge.bl_idname

	def _targets(self, viewport: ViewportSnags) -> list[tuple[Snag, Place]]:
		sight = viewport.sight()
		centres = [(snag, viewport.centre(snag)) for snag in viewport.snags() if sight.badge(snag)]
		return [(snag, centre) for snag, centre in centres if centre is not None]

	def _aim(self, gizmo: Any, snag: Snag, place: Place) -> None:
		assert isinstance(place, Vector)
		gizmo.centre = place
		gizmo.radius = ViewportSnags.BADGE_RADIUS * ViewportSnags(bpy.context).scale
		gizmo.title = snag.title

		if gizmo.number != snag.number:
			gizmo.number = snag.number
			gizmo.target_set_operator("snagtag.jump").snag = snag.number


class SNAGTAG_GGT_labels(_SnagGizmos):
	"""The labels of the snags the viewport sees from their viewpoint."""

	bl_idname = "SNAGTAG_GGT_labels"
	bl_label = "Snag Labels"

	_GIZMO = SNAGTAG_GT_label.bl_idname

	@classmethod
	def setup_keymap(cls, keyconfig: Any) -> Any:
		keymap = keyconfig.keymaps.new(name="Snagtag Labels", space_type="VIEW_3D", region_type="WINDOW")
		# The keymap outlives the add-on: enabling it again finds the double click already there
		if not keymap.keymap_items:
			keymap.keymap_items.new("gizmogroup.gizmo_tweak", "LEFTMOUSE", "DOUBLE_CLICK", any=True)

		return keymap

	def _targets(self, viewport: ViewportSnags) -> list[tuple[Snag, Place]]:
		sight = viewport.sight()
		boxes = [(snag, viewport.label(snag)) for snag in viewport.snags() if sight.drawing(snag)]
		return [(snag, box) for snag, box in boxes if box is not None]

	def _aim(self, gizmo: Any, snag: Snag, place: Place) -> None:
		assert isinstance(place, LabelBox)
		gizmo.box = place

		if gizmo.number != snag.number or gizmo.title != snag.title:
			gizmo.number = snag.number
			gizmo.title = snag.title
			props = gizmo.target_set_operator("snagtag.title")
			props.snag = snag.number
			props.title = snag.title


CLASSES = (SNAGTAG_GT_badge, SNAGTAG_GT_label, SNAGTAG_GGT_badges, SNAGTAG_GGT_labels)
