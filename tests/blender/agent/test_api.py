"""The agent's API: short answers by default, errors that say what to do."""

import bpy
import pytest

import snagtag
from snagtag.core import SnagError
from snagtag.drawing import SnagDrawing


def test_find_lists_what_is_not_closed_in_the_current_scene(make_snag) -> None:
	make_snag("Wall too thin", objects=("Wall", "Roof"))
	make_snag()
	snagtag.update("S2", status="wip")

	assert snagtag.find().splitlines() == [
		"2 snags in scene 'Scene' (open, wip, question, waiting):",
		'S1 open "Wall too thin" | Wall, Roof | 1 entry',
		"S2 wip (no message) | no objects | 1 entry",
	]


def test_find_filters_by_status(make_snag) -> None:
	make_snag("Gap")
	make_snag("Roof")
	snagtag.update("S2", status="waiting", message="Fixed")

	assert snagtag.find(status="waiting").splitlines()[1:] == ['S2 waiting "Roof" | no objects | 2 entries']
	assert snagtag.find(status=["open", "waiting"]).count("\nS") == 2


def test_find_says_how_to_see_more_past_the_limit(make_snag) -> None:
	for _ in range(3):
		make_snag()

	lines = snagtag.find(limit=2).splitlines()

	assert lines[0] == "3 snags in scene 'Scene' (open, wip, question, waiting):"
	assert [line.split()[0] for line in lines[1:3]] == ["S1", "S2"]
	assert lines[3] == "... 1 more: find(limit=3)"


def test_find_in_an_empty_scene_says_so() -> None:
	assert snagtag.find() == "No snags in scene 'Scene' with status open, wip, question, waiting."


def test_find_names_the_scenes_when_one_is_wrong() -> None:
	with pytest.raises(SnagError, match="No scene 'Yrad': scenes are 'Scene'"):
		snagtag.find(scene="Yrad")


def test_find_names_the_statuses_when_one_is_wrong() -> None:
	with pytest.raises(SnagError, match="Unknown status 'done': use one of open, wip, question, waiting, closed"):
		snagtag.find(status="done")


def test_get_shows_the_snag_with_its_thread(make_snag) -> None:
	make_snag("Gap", objects=("Wall",))
	snagtag.update("S1", status="question", message="Left or right?")

	assert snagtag.get("s1").splitlines() == [
		"S1 question \"Gap\" in scene 'Scene' | Wall",
		"thread:",
		"  user: Gap",
		"  agent -> question: Left or right?",
	]


def test_get_in_detail_adds_the_times(make_snag) -> None:
	make_snag("Gap")
	snagtag.update(1, message="Looking")

	entry = snagtag.get(1, detail=True).splitlines()[-1]

	assert entry.startswith("  20") and entry.endswith(" agent: Looking")


def test_get_of_a_missing_snag_points_to_find(make_snag) -> None:
	make_snag()

	with pytest.raises(SnagError, match="No snag S9 in this file; find\\(\\) lists the snags"):
		snagtag.get("S9")


def test_update_answers_in_one_line(make_snag) -> None:
	make_snag()

	assert snagtag.update("S1", status="wip", message="On it") == "S1 is wip; the thread has 1 entry"
	assert snagtag.update("S1", message="Halfway") == "S1 stays wip; the thread has 2 entries"


def test_agent_can_archive_and_a_followup_restores_the_original_snag(make_snag) -> None:
	make_snag("Gap")
	snagtag.update("S1", status="closed", message="Fixed")
	assert "S1 " not in snagtag.find()
	assert 'S1 closed "Gap"' in snagtag.find(status="closed")
	assert "agent -> closed: Fixed" in snagtag.get("S1")
	snagtag.update("S1", message="Follow-up")
	assert 'S1 open "Gap"' in snagtag.find()
	assert snagtag.get("S1").endswith("agent -> open: Follow-up")


def test_help_prints_the_reference(capsys: pytest.CaptureFixture[str]) -> None:
	snagtag.help()

	reference = capsys.readouterr().out
	assert all(name in reference for name in ("find(", "get(", "update(", "wip", "waiting"))


def test_get_in_detail_adds_the_viewpoint_the_anchor_and_the_strokes_in_world_coordinates(plane, top_view) -> None:
	plane.location = (0.0, 0.0, -2.0)
	bpy.context.view_layer.update()
	isolated = top_view(local_view=("Plane",))
	drawing = SnagDrawing(bpy.context.scene)
	drawing.add_stroke(isolated, [(100.0, 50.0), (110.0, 50.0)], thickness=4.0)
	drawing.finish()

	assert snagtag.get("S1", detail=True).splitlines()[:5] == [
		"S1 open (no message) in scene 'Scene' | Plane",
		"viewpoint: persp, eye (0, 0, 10) looking at (0, 0, 0), lens 50 mm, 200x100 px; local view: Plane",
		"anchor: Plane; the strokes follow it",
		"strokes, world coordinates:",
		"  1: 2 points, 4 px, from (0, 0, -2) to (0.864, 0, -2)",
	]


def test_get_in_detail_of_a_snag_made_without_drawing_says_so(make_snag) -> None:
	make_snag("Gap")

	assert snagtag.get("S1", detail=True).splitlines()[1] == "drawing: none"
