"""Exercise the actual chat shader and font drawing in a Blender framebuffer."""

import bpy
import gpu
import pytest
from mathutils import Matrix

from snagtag.chat import ChatWindow
from snagtag.core import Author, ChatDraft, Entry, Snag, Status


@pytest.mark.parametrize("text", ["", "Hello"])
def test_scrollable_chat_paints_inside_its_bounds_and_restores_blending(text) -> None:
	if bpy.app.background:
		gpu.init()

	width, height = 640, 480
	snag = Snag(23, "Scene", status=Status.WAITING)
	snag.thread = [Entry(Author.AGENT, "2026-12-19 12:00", "Проверить раму. " * 20)] * 15
	draft = ChatDraft(text, len(text))
	window = ChatWindow(snag, draft, 1, (width, height), scroll=40)
	window.pointed = window.buttons[0].centre
	offscreen = gpu.types.GPUOffScreen(width, height)

	try:
		with offscreen.bind(), gpu.matrix.push_pop(), gpu.matrix.push_pop_projection():
			target = gpu.state.active_framebuffer_get()
			target.clear(color=(0.0, 0.0, 0.0, 0.0))
			gpu.matrix.load_matrix(Matrix.Identity(4))
			gpu.matrix.load_projection_matrix(
				Matrix(((2 / width, 0, 0, -1), (0, 2 / height, 0, -1), (0, 0, 1, 0), (0, 0, 0, 1)))
			)
			mode = gpu.state.blend_get()
			scissor = tuple(gpu.state.scissor_get())
			window.paint()

			assert gpu.state.blend_get() == mode
			assert tuple(gpu.state.scissor_get()) == scissor

			send = next(button for button in window.buttons if button.name == "send")
			r, g, b, a = target.read_color(int(send.low.x + 6), int(send.centre.y), 1, 1, 4, 0, "FLOAT")[0][0]

			assert b > 0.8 and b > g > r and a > 0.98
			assert target.read_color(5, 5, 1, 1, 4, 0, "FLOAT")[0][0][3] == 0
			assert target.read_color(int(window.left + 8), int(window.high.y - 16), 1, 1, 4, 0, "FLOAT")[0][0][3] > 0.9
	finally:
		offscreen.free()
