"""Snags kept in the scene data: numbers, scenes, undo and the copy beside the .blend."""

import json
from pathlib import Path

import bpy
import pytest

import snagtag
from snagtag.core import Author, SnagError
from snagtag.storage import SnagStore


def test_numbers_run_across_scenes_and_are_never_reused(make_snag) -> None:
	yard = bpy.data.scenes.new("Yard")

	assert make_snag("Gap") == "S1"
	assert make_snag("Fence", scene=yard) == "S2"

	SnagStore().delete(2)

	assert make_snag("Roof") == "S3"


def test_deleting_a_scene_gives_none_of_its_numbers_again(make_snag) -> None:
	yard = bpy.data.scenes.new("Yard")
	make_snag("Gap")
	make_snag("Fence", scene=yard)

	bpy.data.scenes.remove(yard)

	assert make_snag("Roof") == "S3"


def test_a_number_held_by_two_copied_scenes_asks_the_user_to_choose(make_snag) -> None:
	make_snag("Gap")
	bpy.ops.scene.new(type="FULL_COPY")

	with pytest.raises(SnagError, match="S1 is in scenes 'Scene' and 'Scene.001'"):
		snagtag.get("S1")


def test_snags_belong_to_their_scene(make_snag) -> None:
	yard = bpy.data.scenes.new("Yard")
	make_snag("Gap")
	make_snag("Fence", scene=yard)

	assert "Gap" in snagtag.find() and "Fence" not in snagtag.find()
	assert "Fence" in snagtag.find(scene="Yard") and "Gap" not in snagtag.find(scene="Yard")


def test_ctrl_z_undoes_the_agents_last_change(make_snag) -> None:
	make_snag("Gap")
	snagtag.update("S1", status="wip", message="On it")

	bpy.ops.ed.undo()

	assert SnagStore().load(1).status == "open"
	assert [entry.text for entry in SnagStore().load(1).thread] == ["Gap"]


def test_snags_survive_saving_and_reopening(make_snag, tmp_path: Path) -> None:
	make_snag("Gap", objects=("Wall",))
	snagtag.update("S1", status="question", message="Which side?")
	blend = tmp_path / "house.blend"
	bpy.ops.wm.save_as_mainfile(filepath=str(blend))

	bpy.ops.wm.open_mainfile(filepath=str(blend))

	snag = SnagStore().load(1)
	assert (snag.gist, snag.status, snag.objects) == ("Gap", "question", ["Wall"])
	assert snag.thread[1].text == "Which side?"


def test_the_title_of_an_older_snag_is_read_and_saved_as_its_first_message(make_snag) -> None:
	make_snag()
	snagtag.update("S1", status="wip", message="On it")
	data = bpy.context.scene.snagtag.snags[0]
	data.title = "Gap"

	snag = SnagStore().load(1)
	SnagStore().save(snag)

	assert [(entry.author, entry.text) for entry in snag.thread] == [(Author.USER, "Gap"), (Author.AGENT, "On it")]
	assert SnagStore().load(1) == snag
	assert data.title == ""


def test_saving_writes_the_copy_beside_the_blend(make_snag, tmp_path: Path) -> None:
	make_snag("Gap")
	yard = bpy.data.scenes.new("Yard")
	make_snag("Fence", scene=yard)

	bpy.ops.wm.save_as_mainfile(filepath=str(tmp_path / "house.blend"))

	copy = json.loads((tmp_path / "house.snags" / "snags.json").read_text(encoding="utf-8"))
	assert [(snag["name"], snag["scene"]) for snag in copy["snags"]] == [("S1", "Scene"), ("S2", "Yard")]


def test_save_copy_writes_the_copy_beside_the_saved_copy(make_snag, tmp_path: Path) -> None:
	make_snag("Gap")
	bpy.ops.wm.save_as_mainfile(filepath=str(tmp_path / "house.blend"))

	bpy.ops.wm.save_as_mainfile(filepath=str(tmp_path / "backup.blend"), copy=True)

	assert (tmp_path / "backup.snags" / "snags.json").exists()


def test_a_snag_follows_its_renamed_object(make_snag) -> None:
	make_snag("Gap", objects=("Wall",))

	bpy.data.objects["Wall"].name = "Wall.north"

	assert SnagStore().load(1).objects == ["Wall.north"]


def test_the_viewport_reads_the_snags_again_only_after_a_change(make_snag) -> None:
	scene = bpy.context.scene
	make_snag("Gap")
	store = SnagStore()

	first = store.shown(scene)

	assert store.shown(scene) is first

	store.delete(1)

	assert store.shown(scene) == []
	make_snag("Roof")
	assert [snag.number for snag in store.shown(scene)] == [2]

	SnagStore.forget()

	assert store.shown(scene) is not first
