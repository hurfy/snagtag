"""The Snagtag panel in the Scene tab: which snags its list shows, and the user's answers from it."""

from types import SimpleNamespace

import bpy
import pytest

import snagtag
from snagtag.core import Status, Stroke
from snagtag.panel import SnagFilter, SnagRow
from snagtag.panel.operators import SNAGTAG_OT_delete
from snagtag.storage import SnagStore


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


def test_closing_from_the_panel_adds_the_status_to_the_thread(make_snag) -> None:
	make_snag("Gap")

	bpy.ops.snagtag.set_status(snag=1, status="closed")

	assert snagtag.get("S1").startswith('S1 closed "Gap"')
	assert last_entry("S1") == "  user -> closed"


def test_a_closed_snag_returns_to_open(make_snag) -> None:
	make_snag("Gap")
	bpy.ops.snagtag.set_status(snag=1, status="closed")

	bpy.ops.snagtag.set_status(snag=1, status="open")

	assert last_entry("S1") == "  user -> open"


def test_the_panel_returns_to_open_only_a_waiting_or_closed_snag(make_snag) -> None:
	for title in ("Gap", "Seam", "Hole", "Dent"):
		make_snag(title)

	statuses(Status.OPEN, Status.WIP, Status.WAITING, Status.CLOSED)
	rows = [SnagRow(snag) for snag in SnagStore().snags(bpy.context.scene)]

	assert [row.choices for row in rows] == [
		[Status.CLOSED],
		[Status.CLOSED],
		[Status.CLOSED, Status.OPEN],
		[Status.OPEN],
	]


def test_a_waiting_snag_goes_back_to_open_only_with_a_reason(make_snag) -> None:
	make_snag("Gap")
	statuses(Status.WAITING)

	with pytest.raises(RuntimeError, match="Say why snag 1 goes back to open"):
		bpy.ops.snagtag.set_status(snag=1, status="open")

	bpy.ops.snagtag.set_status(snag=1, status="open", reason="Still loose")

	assert last_entry("S1") == "  user -> open: Still loose"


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
