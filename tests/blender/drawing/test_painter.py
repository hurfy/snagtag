"""Strokes painted with the GPU: dots and the ends of lines are round on every backend."""

import math

import bpy
import gpu
import pytest
from mathutils import Matrix, Vector

from snagtag.viewport.painter import StrokePainter

SIZE = 64


def canvas(strokes: list[tuple[list[Vector], float]]) -> list[float]:
	"""Paint ``strokes`` in clip space onto an empty target and return the alpha of every pixel."""

	if bpy.app.background:
		gpu.init()  # type: ignore[attr-defined]

	offscreen = gpu.types.GPUOffScreen(SIZE, SIZE)

	with offscreen.bind():
		target = gpu.state.active_framebuffer_get()
		target.clear(color=(0.0, 0.0, 0.0, 0.0))

		with gpu.matrix.push_pop():
			gpu.matrix.load_matrix(Matrix.Identity(4))
			gpu.matrix.load_projection_matrix(Matrix.Identity(4))
			StrokePainter().paint(strokes, (1.0, 0.0, 0.0, 1.0), (SIZE, SIZE))

		pixels = target.read_color(0, 0, SIZE, SIZE, 4, 0, "FLOAT")

	offscreen.free()
	pixels.dimensions = SIZE * SIZE * 4
	return [pixels[alpha] for alpha in range(3, SIZE * SIZE * 4, 4)]


def painted(strokes: list[tuple[list[Vector], float]]) -> int:
	"""Count the pixels ``strokes`` cover."""

	return sum(1 for alpha in canvas(strokes) if alpha > 0.5)


def test_a_dot_is_a_disc_not_a_square() -> None:
	# An 18 px stroke makes a 20 px dot
	covered = painted([([Vector((0.0, 0.0, 0.0))], 18.0)])

	assert covered == pytest.approx(math.pi * 10 * 10, rel=0.15)


def test_a_line_has_round_ends() -> None:
	# 32 px long and 16 px wide: a 16 by 32 band and a half disc at each end, not 16 by 48 of square caps
	covered = painted([([Vector((-0.5, 0.0, 0.0)), Vector((0.5, 0.0, 0.0))], 16.0)])

	assert covered == pytest.approx(16 * 32 + math.pi * 8 * 8, rel=0.04)


def test_a_line_through_many_points_looks_the_same_as_through_its_ends() -> None:
	# A hand stroke has a point every pixel or two: its joints must not show as beads along the edges
	start, end = Vector((-0.7, -0.2, 0.0)), Vector((0.7, 0.3, 0.0))
	dense = [start.lerp(end, step / 40) for step in range(41)]

	bumps = [abs(a - b) for a, b in zip(canvas([(dense, 5.0)]), canvas([([start, end], 5.0)]), strict=True)]

	assert sum(bumps) < 1.0


def test_stored_batches_follow_the_projection_size_and_source_but_keep_fades_cheap(monkeypatch) -> None:
	if bpy.app.background:
		gpu.init()

	painter = StrokePainter()
	created = []
	prepare = painter._prepare

	def track(*args):
		created.append(args)
		return prepare(*args)

	monkeypatch.setattr(painter, "_prepare", track)
	strokes = [([Vector((0.0, 0.0, 0.0))], 8.0)]
	size = (SIZE, SIZE)
	offscreen = gpu.types.GPUOffScreen(*size)

	try:
		with offscreen.bind(), gpu.matrix.push_pop(), gpu.matrix.push_pop_projection():
			gpu.matrix.load_matrix(Matrix.Identity(4))
			gpu.matrix.load_projection_matrix(Matrix.Identity(4))
			target = gpu.state.active_framebuffer_get()
			mode = gpu.state.blend_get(), gpu.state.depth_test_get()

			for alpha in (1.0, 0.5):
				target.clear(color=(0.0, 0.0, 0.0, 0.0))
				painter.paint(strokes, (1, 0, 0, alpha), size)
				pixel = target.read_color(32, 32, 1, 1, 4, 0, "FLOAT")
				assert pixel[0][0][0] == pytest.approx(alpha, abs=0.01)

			assert len(created) == 1
			gpu.matrix.load_matrix(Matrix.Translation((0.5, 0, 0)))
			target.clear(color=(0.0, 0.0, 0.0, 0.0))
			painter.paint(strokes, (1, 0, 0, 1), size)
			assert target.read_color(48, 32, 1, 1, 4, 0, "FLOAT")[0][0][0] > 0.9
			assert target.read_color(32, 32, 1, 1, 4, 0, "FLOAT")[0][0][0] == 0
			painter.paint(strokes, (1, 0, 0, 1), (32, 64))
			painter.paint(list(strokes), (1, 0, 0, 1), (32, 64))
			assert len(created) == 4
			assert (gpu.state.blend_get(), gpu.state.depth_test_get()) == mode
	finally:
		offscreen.free()
