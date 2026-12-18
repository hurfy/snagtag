"""The viewpoint a snag was drawn from and its strokes, without Blender."""

from dataclasses import replace

from snagtag.core import Perspective, Snag, Stroke, Viewpoint, ViewPose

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


def test_a_viewpoint_matches_itself_when_blender_kept_its_turn_a_little_short_of_unit_length() -> None:
	short = replace(FRONT, rotation=(0.6176912188529968, 0.695016622543335, 0.031808361411094666, -0.3666026294231415))

	assert short.matches(short)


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


def test_a_drawn_snag_keeps_its_views_strokes_and_anchor_in_the_dict_form() -> None:
	snag = Snag(
		1,
		"Gap",
		"Scene",
		["Wall"],
		views=[replace(FRONT, local_view=("Wall",)), replace(FRONT, location=(5.0, 0.0, 0.0))],
		strokes=[Stroke(((0.0, 0.0, 1.0), (0.5, 0.0, 1.0)), 3.0), Stroke(((1.0, 0.0, 1.0),), 3.0, view=1)],
		anchor="Wall",
	)

	data = snag.to_dict()

	assert data["anchor"] == "Wall"
	assert data["strokes"][0] == {"thickness": 3.0, "points": [[0.0, 0.0, 1.0], [0.5, 0.0, 1.0]], "view": 0}
	assert data["views"][0]["perspective"] == "persp" and data["views"][0]["local_view"] == ["Wall"]
	assert Snag.from_dict(data) == snag


def test_a_snag_drawn_before_views_reads_its_one_viewpoint_as_its_first_view() -> None:
	data = Snag(1, "Gap", "Scene", views=[FRONT], strokes=[Stroke(((0.0, 0.0, 1.0),), 3.0)]).to_dict()
	data["viewpoint"] = data.pop("views")[0]
	del data["strokes"][0]["view"]

	snag = Snag.from_dict(data)

	assert snag.views == [FRONT] and snag.strokes[0].view == 0


def test_a_snag_from_an_older_copy_has_no_drawing() -> None:
	data = Snag(1, "Gap", "Scene").to_dict()

	for key in ("views", "strokes", "anchor"):
		del data[key]

	assert Snag.from_dict(data) == Snag(1, "Gap", "Scene")


def test_a_moved_viewpoint_sees_the_moved_scene_as_before() -> None:
	# A view from 10 m above the origin, looking down
	above = replace(FRONT, location=(0.0, 0.0, 0.0), view_matrix=(1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, -10, 0, 0, 0, 1))

	moved = above.moved((3.0, -1.0, 2.0))

	assert moved.location == (3.0, -1.0, 2.0)
	assert moved.view_matrix == (1, 0, 0, -3, 0, 1, 0, 1, 0, 0, 1, -12, 0, 0, 0, 1)
	assert moved.window_matrix == above.window_matrix
	assert moved.rotation == above.rotation


def test_a_viewpoint_gives_the_pose_of_the_view() -> None:
	assert FRONT.pose == ViewPose((1.0, 2.0, 0.5), (0.7071068, 0.7071068, 0.0, 0.0), 8.0, 50.0)
