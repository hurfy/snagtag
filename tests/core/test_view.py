"""The viewpoint a snag was drawn from and its strokes, without Blender."""

from dataclasses import replace

from snagtag.core import Perspective, Snag, Stroke, Viewpoint

IDENTITY = (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0)

FRONT = Viewpoint(
	perspective=Perspective.PERSP,
	location=(1.0, 2.0, 0.5),
	rotation=(0.7071068, 0.7071068, 0.0, 0.0),
	distance=8.0,
	lens=50.0,
	view_matrix=IDENTITY,
	window_matrix=IDENTITY,
	size=(1280, 720),
)


def test_a_viewpoint_matches_itself_and_the_same_turn_written_with_the_other_sign() -> None:
	flipped = replace(FRONT, rotation=(-0.7071068, -0.7071068, 0.0, 0.0))

	assert FRONT.matches(FRONT)
	assert FRONT.matches(flipped)


def test_a_resized_viewport_still_matches() -> None:
	assert FRONT.matches(replace(FRONT, size=(640, 900), window_matrix=(2.0, *IDENTITY[1:])))


def test_navigating_away_breaks_the_match() -> None:
	assert not FRONT.matches(replace(FRONT, location=(1.0, 2.0, 0.6)))
	assert not FRONT.matches(replace(FRONT, rotation=(0.7, 0.7141428, 0.0, 0.0)))
	assert not FRONT.matches(replace(FRONT, distance=8.1))
	assert not FRONT.matches(replace(FRONT, lens=35.0))
	assert not FRONT.matches(replace(FRONT, perspective=Perspective.ORTHO))


def test_local_view_is_part_of_the_viewpoint() -> None:
	isolated = replace(FRONT, local_view=("Wall", "Roof"))

	assert not FRONT.matches(isolated)
	assert isolated.matches(replace(FRONT, local_view=("Roof", "Wall")))


def test_a_camera_viewpoint_matches_by_the_camera_view() -> None:
	camera = replace(FRONT, perspective=Perspective.CAMERA)
	moved = (*IDENTITY[:3], 0.5, *IDENTITY[4:])

	assert camera.matches(replace(camera, location=(9.0, 9.0, 9.0), lens=20.0))
	assert not camera.matches(replace(camera, view_matrix=moved))


def test_a_drawn_snag_keeps_its_viewpoint_strokes_and_anchor_in_the_dict_form() -> None:
	snag = Snag(
		1,
		"Gap",
		"Scene",
		["Wall"],
		viewpoint=replace(FRONT, local_view=("Wall",)),
		strokes=[Stroke(((0.0, 0.0, 1.0), (0.5, 0.0, 1.0)), 3.0)],
		anchor="Wall",
	)

	data = snag.to_dict()

	assert data["anchor"] == "Wall"
	assert data["strokes"] == [{"thickness": 3.0, "points": [[0.0, 0.0, 1.0], [0.5, 0.0, 1.0]]}]
	assert data["viewpoint"]["perspective"] == "persp" and data["viewpoint"]["local_view"] == ["Wall"]
	assert Snag.from_dict(data) == snag


def test_a_snag_from_an_older_copy_has_no_drawing() -> None:
	data = Snag(1, "Gap", "Scene").to_dict()

	for key in ("viewpoint", "strokes", "anchor"):
		del data[key]

	assert Snag.from_dict(data) == Snag(1, "Gap", "Scene")
