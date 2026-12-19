"""Where the pointer meets the snags in the viewport: badges to click, labels to double-click.

The overlay draws the badges and labels; these gizmos find them under the pointer and run their operators. Gizmos
take the pointer before the active tool does, so a badge answers to it whatever the tool: the arrow shows over it,
a click goes to its snag, a right click opens the snag's chat, and while the pointer rests on it the snag's card
shows its thread.
"""

from collections.abc import Generator, Sequence
from contextlib import contextmanager
from itertools import zip_longest
from typing import Any, ClassVar

import bpy
import gpu
from mathutils import Matrix, Vector

from ..core import Snag
from .card import BadgeCard
from .snags import LabelBox, ViewportSnags


@contextmanager
def _pixel_space(region: bpy.types.Region) -> Generator[None]:
	"""Draw in region pixels whatever matrices the caller left."""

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


class SNAGTAG_GT_card(bpy.types.Gizmo):
	"""The card of the badge under the pointer; the card itself never takes the pointer."""

	bl_idname = "SNAGTAG_GT_card"
	__slots__ = ("centre", "snag")

	def setup(self) -> None:
		self.centre = Vector((0.0, 0.0))
		self.snag: Snag | None = None

	def draw(self, context: bpy.types.Context) -> None:
		region = context.region

		if self.snag is None or region is None:
			return

		scale = ViewportSnags(context).scale

		with _pixel_space(region):
			card = BadgeCard(self.snag, scale)
			card.paint(self.centre, ViewportSnags.BADGE_RADIUS * scale, (region.width, region.height))


class SNAGTAG_GT_label(bpy.types.Gizmo):
	"""A snag's label under the pointer: a double click opens the snag's chat."""

	bl_idname = "SNAGTAG_GT_label"
	__slots__ = ("box", "number")

	def setup(self) -> None:
		self.box = LabelBox(0.0, 0.0, 0.0, 0.0)
		self.number = 0

	def draw(self, context: bpy.types.Context) -> None:
		pass

	def test_select(self, context: bpy.types.Context, location: Sequence[int] | None) -> int:
		return 0 if location is not None and self.box.holds(Vector(location)) else -1


class SNAGTAG_GGT_badges(bpy.types.GizmoGroup):
	"""The badges of the snags whose viewpoint the viewport is away from, each under an invisible round button.

	Over a button the pointer is the arrow, a click goes to the badge's snag and a right click opens its chat. Its
	card shows while the pointer rests there, except for the snag just opened.
	"""

	bl_idname = "SNAGTAG_GGT_badges"
	bl_label = "Snag Badges"
	bl_space_type = "VIEW_3D"
	bl_region_type = "WINDOW"
	# A 2D group: the buttons are in region pixels and as big as the badges at any zoom
	bl_options = {"PERSISTENT", "SCALE"}  # noqa: RUF012 - fake-bpy-module declares it on instances

	# The snag whose chat is open, by viewport region: its card waits until the pointer leaves the badge
	_hushed: ClassVar[dict[int, int]] = {}

	_card: Any
	_buttons: dict[int, Any]
	_spare: list[Any]

	@classmethod
	def poll(cls, context: bpy.types.Context) -> bool:
		return ViewportSnags(context).ready

	@classmethod
	def setup_keymap(cls, keyconfig: Any) -> Any:
		keymap = keyconfig.keymaps.new(name="Snagtag Badges", space_type="VIEW_3D", region_type="WINDOW")

		# The keymap outlives the add-on: enabling it again finds the clicks already there
		if not keymap.keymap_items:
			keymap.keymap_items.new("gizmogroup.gizmo_tweak", "LEFTMOUSE", "PRESS")
			keymap.keymap_items.new("snagtag.chat", "RIGHTMOUSE", "PRESS")

		# The right click of older versions opened a popup card, the chat took its place
		for item in keymap.keymap_items:
			if item.idname == "snagtag.card":
				item.idname = "snagtag.chat"

		return keymap

	@classmethod
	def hush(cls, region: bpy.types.Region, number: int) -> None:
		"""Hide the card of snag ``number`` in ``region`` until the pointer leaves its badge."""

		cls._hushed[region.as_pointer()] = number
		region.tag_redraw()

	def setup(self, context: bpy.types.Context) -> None:
		# fake-bpy-module 5.1 does not type the gizmo collection's new method
		gizmos: Any = self.gizmos
		self._card = gizmos.new(SNAGTAG_GT_card.bl_idname)
		self._card.hide = self._card.hide_select = True
		self._buttons = {}
		self._spare = []

	def draw_prepare(self, context: bpy.types.Context) -> None:
		viewport = ViewportSnags(context)
		pointed = next((number for number, button in self._buttons.items() if button.is_highlight), None)
		badges = {snag.number: (snag, centre) for snag, centre in viewport.badges()} if viewport.ready else {}

		for number in [number for number in self._buttons if number not in badges]:
			button = self._buttons.pop(number)
			button.hide = True
			self._spare.append(button)

		for number, (_, centre) in badges.items():
			button = self._buttons.get(number) or self._button(number)
			button.matrix_basis = Matrix.Translation((centre.x, centre.y, 0.0))

		card = None if self._hushes(context, pointed) or pointed is None else badges.get(pointed)
		self._card.hide = card is None

		if card is not None:
			self._card.snag, self._card.centre = card

	def _button(self, number: int) -> Any:
		"""Give the badge of snag ``number`` a button: a spare one, or a new one."""

		if self._spare:
			button = self._spare.pop()
			button.hide = False
		else:
			# fake-bpy-module 5.1 does not type the gizmo collection's new method
			gizmos: Any = self.gizmos
			button = gizmos.new("GIZMO_GT_button_2d")
			# Nothing to draw: the overlay draws the badge, the arrow comes without the drag cursor
			button.icon = "NONE"
			button.draw_options = set()
			button.alpha = button.alpha_highlight = 0.0
			button.show_drag = False
			button.use_tooltip = False
			button.scale_basis = ViewportSnags.BADGE_RADIUS

		button.target_set_operator("snagtag.jump").snag = number
		self._buttons[number] = button
		return button

	def _hushes(self, context: bpy.types.Context, pointed: int | None) -> bool:
		"""Tell whether the card of snag ``pointed``, None off the badges, waits: the snag was just opened.

		The card stops waiting once the pointer leaves the badge.
		"""

		region = context.region
		key = region.as_pointer() if region else 0
		hushed = self._hushed.get(key)

		if hushed is not None and hushed != pointed:
			del self._hushed[key]
			return False

		return hushed is not None


class SNAGTAG_GGT_labels(bpy.types.GizmoGroup):
	"""The labels of the snags the viewport sees from their viewpoint, each under a gizmo as big as the label."""

	bl_idname = "SNAGTAG_GGT_labels"
	bl_label = "Snag Labels"
	bl_space_type = "VIEW_3D"
	bl_region_type = "WINDOW"
	# A 2D group, as the labels are boxes of region pixels
	bl_options = {"PERSISTENT", "SCALE"}  # noqa: RUF012 - fake-bpy-module declares it on instances

	@classmethod
	def poll(cls, context: bpy.types.Context) -> bool:
		return ViewportSnags(context).ready

	@classmethod
	def setup_keymap(cls, keyconfig: Any) -> Any:
		keymap = keyconfig.keymaps.new(name="Snagtag Labels", space_type="VIEW_3D", region_type="WINDOW")

		# The keymap outlives the add-on: enabling it again finds the double click already there
		if not keymap.keymap_items:
			keymap.keymap_items.new("gizmogroup.gizmo_tweak", "LEFTMOUSE", "DOUBLE_CLICK", any=True)

		return keymap

	def setup(self, context: bpy.types.Context) -> None:
		pass

	def draw_prepare(self, context: bpy.types.Context) -> None:
		viewport = ViewportSnags(context)
		targets = self._targets(viewport) if viewport.ready and viewport.snags() else []
		# fake-bpy-module 5.1 does not type the gizmo collection's new method
		gizmos: Any = self.gizmos

		while len(gizmos) < len(targets):
			gizmos.new(SNAGTAG_GT_label.bl_idname)

		for gizmo, target in zip_longest(list(gizmos), targets):
			gizmo.hide = target is None

			if target is not None:
				self._aim(gizmo, *target)

	@staticmethod
	def _targets(viewport: ViewportSnags) -> list[tuple[Snag, LabelBox]]:
		sight = viewport.sight()
		boxes = [
			(snag, viewport.label(snag, view)) for snag in viewport.snags() if (view := sight.view(snag)) is not None
		]
		return [(snag, box) for snag, box in boxes if box is not None]

	@staticmethod
	def _aim(gizmo: Any, snag: Snag, box: LabelBox) -> None:
		gizmo.box = box

		if gizmo.number != snag.number:
			gizmo.number = snag.number
			gizmo.target_set_operator("snagtag.chat").snag = snag.number


CLASSES = (SNAGTAG_GT_card, SNAGTAG_GT_label, SNAGTAG_GGT_badges, SNAGTAG_GGT_labels)
