"""The Snagtag panel in the Scene tab: which snags its list shows, and the user's answers from it."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import bpy

import snagtag
from snagtag.core import Status, Stroke
from snagtag.panel import SnagFilter, SnagRow
from snagtag.panel.operators import SNAGTAG_OT_delete
from snagtag.panel.ui import _draw_snags
from snagtag.storage import SnagStore
from snagtag.viewport import ViewportJump


def statuses(*values: Status) -> None:
	store = SnagStore()

	for number, status in enumerate(values, 1):
		snag = store.load(number)
		snag.status = status
		store.save(snag)


def listed(filter_name: str) -> list[str]:
	snags = SnagStore().snags(bpy.context.scene)
	return [snag.name for snag in snags if SnagFilter(filter_name).shows(snag)]


def last_entry(name: str) -> str:
	return snagtag.get(name).splitlines()[-1]


def test_the_list_shows_the_snags_still_in_work_and_the_archive_the_closed_ones(make_snag) -> None:
	for title in ("Gap", "Seam", "Hole"):
		make_snag(title)

	statuses(Status.OPEN, Status.WIP, Status.CLOSED)

	assert listed("active") == ["S1", "S2"]
	assert listed("wip") == ["S2"]
	assert listed("archive") == ["S3"]


def test_list_clicks_use_a_direct_scene_path_even_when_reselecting_the_same_snag(make_snag, monkeypatch) -> None:
	make_snag("First")
	make_snag("Second")
	scene = bpy.context.scene
	jumps = []
	monkeypatch.setattr(ViewportJump, "schedule", lambda window, number, area: jumps.append(number))
	layout = MagicMock()
	context = SimpleNamespace(scene=scene, area=None, preferences=None, region=None)

	_draw_snags(layout, context)
	owner, prop = layout.column.return_value.template_list.call_args.args[4:6]

	# Resolving a nested owner on click can walk every object reference in every saved view.
	assert owner == scene
	assert prop == SNAGTAG_OT_delete.LIST_ROW

	for _ in range(2):
		setattr(owner, prop, 1)

	assert jumps == [2, 2]
	assert scene.snagtag_panel.active_index == 1

	scene.snagtag_panel.query = "First"
	assert getattr(owner, prop) == 0
	assert jumps == [2, 2]


def test_a_row_shows_the_status_colour_and_marks_an_orphan(plane, top_view) -> None:
	scene = bpy.context.scene
	SnagStore().add(scene, [plane], [top_view()], [Stroke(((0.0, 0.0, 0.0),), 3.0)], plane)
	kept = SnagRow(SnagStore().load(1))
	scene.collection.objects.unlink(plane)
	orphan = SnagRow(SnagStore().load(1))

	assert (kept.text, kept.icon, kept.orphan_icon) == ("1", "STRIP_COLOR_05", "NONE")
	assert orphan.orphan_icon == "UNLINKED"


def test_a_row_shows_the_first_line_of_the_first_message(make_snag) -> None:
	make_snag("Gap at the door\nleft side")

	assert SnagRow(SnagStore().load(1)).text == "1 Gap at the door"


def test_enter_in_the_message_field_sends_to_the_chosen_snag_and_clears_it(make_snag) -> None:
	make_snag("Gap")
	make_snag("Seam")
	panel = bpy.context.scene.snagtag_panel
	panel["active_index"] = 1

	panel.draft = "  Looks fine "

	assert last_entry("S2") == "  user: Looks fine"
	assert last_entry("S1") == "  user: Gap"
	assert panel.draft == ""


def test_an_empty_message_sends_nothing(make_snag) -> None:
	make_snag()

	bpy.context.scene.snagtag_panel.draft = "   "

	assert SnagStore().load(1).thread == []


def test_only_delete_remains_for_manual_management() -> None:
	assert "set_status" not in dir(bpy.ops.snagtag)
	assert "delete" in dir(bpy.ops.snagtag)


def test_reply_from_archive_reopens_and_keeps_focus(make_snag) -> None:
	make_snag("Gap")
	make_snag("Hole")
	snagtag.update(1, status="closed", message="Fixed")
	panel = bpy.context.scene.snagtag_panel
	panel.filter = "archive"
	panel.draft = "Still loose"
	assert listed("active") == ["S1", "S2"]
	assert panel.filter == "active"
	assert panel.active_index == 0
	assert last_entry("S1") == "  user -> open: Still loose"
	assert panel.draft == ""


def test_blank_panel_message_leaves_the_snag_closed(make_snag) -> None:
	make_snag("Gap")
	snagtag.update(1, status="closed")
	panel = bpy.context.scene.snagtag_panel
	panel.filter = "archive"
	panel.draft = "   "
	assert listed("archive") == ["S1"]
	assert last_entry("S1") == "  agent -> closed"


def test_the_delete_key_takes_the_snag_chosen_in_the_list_only_over_the_list(make_snag) -> None:
	for title in ("Gap", "Seam", "Hole"):
		make_snag(title)

	statuses(Status.OPEN, Status.OPEN, Status.CLOSED)
	scene = bpy.context.scene
	over_list = SimpleNamespace(scene=scene, property=(scene, SNAGTAG_OT_delete.LIST_ROW, 0))
	elsewhere = SimpleNamespace(scene=scene, property=(scene, "render.fps", 0))
	chosen = []

	for row in range(3):
		scene.snagtag_panel["active_index"] = row
		chosen.append(SNAGTAG_OT_delete.chosen(over_list))

	assert chosen == [1, 2, 0]
	assert SNAGTAG_OT_delete.chosen(elsewhere) == 0
	assert SNAGTAG_OT_delete.chosen(SimpleNamespace(scene=scene, property=None)) == 0


def test_a_snag_deleted_from_the_panel_is_gone(make_snag) -> None:
	make_snag("Gap")
	make_snag("Seam")

	bpy.ops.snagtag.delete(snag=1)

	assert listed("active") == ["S2"]
