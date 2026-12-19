"""Panel filtering, archive actions and legacy messages without reading the whole scene."""

from types import SimpleNamespace

import bpy

import snagtag
from snagtag.core import Author, Entry, Status
from snagtag.panel import SnagFilter, SnagRow
from snagtag.panel.operators import SNAGTAG_OT_delete
from snagtag.storage import SnagStore


def test_search_uses_the_thread_but_never_reads_strokes(make_snag, monkeypatch) -> None:
	make_snag("One")
	make_snag("Two")
	scene = bpy.context.scene
	store = SnagStore()
	snag = store.load(2)
	snag.change(Author.AGENT, Entry.now(), Status.QUESTION, "Какой угол?")
	store.save(snag)

	def forbid(*args):
		raise AssertionError("Filtering the panel reconstructed a whole snag")

	monkeypatch.setattr(SnagStore, "_snag", forbid)
	panel = scene.snagtag_panel
	panel.query = "УГОЛ"

	assert panel.active_index == 1
	assert SnagRow(scene.snagtag.snags[1]).text == "2 Two"
	assert SnagFilter("question", "#2").shows(scene.snagtag.snags[1])
	assert not SnagFilter("archive", "угол").shows(scene.snagtag.snags[1])

	selection = SimpleNamespace(scene=scene, property=(scene, SNAGTAG_OT_delete.LIST_ROW, 0))
	assert SNAGTAG_OT_delete.chosen(selection) == 2

	panel.query = "missing"
	assert SNAGTAG_OT_delete.chosen(selection) == 0


def test_archive_and_active_never_answer_a_hidden_row(make_snag) -> None:
	make_snag("One")
	make_snag("Two")
	panel = bpy.context.scene.snagtag_panel
	snagtag.update(1, status="closed")

	assert panel.active_index == 1

	panel.filter = "archive"
	assert panel.active_index == 0

	panel.draft = "Archive reply"
	assert panel.filter == "active"
	assert panel.active_index == 0
	assert SnagStore().load(1).thread[-1].text == "Archive reply"
	assert len(SnagStore().load(2).thread) == 1


def test_legacy_title_and_recent_entries_share_the_same_order(make_snag) -> None:
	make_snag("First")
	store = SnagStore()
	snag = store.load(1)

	for i in range(5):
		snag.change(Author.USER, Entry.now(), message=str(i))

	store.save(snag)
	data = bpy.context.scene.snagtag.snags[0]
	data.title = "Old title"

	assert SnagFilter("active", "OLD").shows(data)
	assert SnagRow(data).text == "1 Old title"
	assert store.entries(data, 4) == snag.thread[-4:]
	assert store.entries(data, 7) == store.load(1).thread
