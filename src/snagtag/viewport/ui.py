"""Drawing primitives shared by the viewport chat, badge, label and hover card."""

from functools import lru_cache
from typing import Any, Literal

import blf
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from mathutils import Vector

from ..core import Status
from .palette import Colour, StatusPalette
from .text import TextWrap


class Theme:
	"""Display colours on the dark viewport surfaces."""

	SURFACE: Colour = (0.086, 0.094, 0.114, 1)
	EDGE: Colour = (0.20, 0.215, 0.245, 1)
	THREAD: Colour = (0.058, 0.07, 0.09, 1)
	DIVIDER: Colour = (0.176, 0.184, 0.21, 1)
	CONTROL: Colour = (0.145, 0.16, 0.195, 1)
	INPUT: Colour = (0.043, 0.051, 0.07, 1)
	OUTLINE: Colour = (0.28, 0.345, 0.455, 1)
	MINE: Colour = (0.14, 0.33, 0.655, 1)
	ACCENT: Colour = (0.185, 0.415, 0.865, 1)
	HOVER: Colour = (0.24, 0.485, 0.965, 1)
	FOCUS: Colour = (0.56, 0.74, 1.0, 1)
	TEXT: Colour = (0.945, 0.955, 0.975, 1)
	WHITE: Colour = (1, 1, 1, 1)
	MUTED: Colour = (0.69, 0.72, 0.77, 1)
	NOTICE: Colour = (1, 0.74, 0.40, 1)

	@staticmethod
	def ink(status: Status) -> Colour:
		"""Lighten the stroke colour for small status text."""

		r, g, b, _ = StatusPalette.colour(status)
		return (0.56 + 0.44 * r, 0.56 + 0.44 * g, 0.56 + 0.44 * b, 1)


@lru_cache(maxsize=256)
def _framebuffer(colour: Colour) -> Colour:
	"""The viewport encodes linear shader output to sRGB. Background RGBA8 targets store it directly."""

	if bpy.app.background:
		return colour

	def linear(value: float) -> float:
		return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

	r, g, b, a = colour
	return linear(r), linear(g), linear(b), a


@lru_cache(maxsize=1)
def _quad() -> tuple[Any, Any]:
	"""One reusable quad. Evaluate rounded corners, border and antialiasing together, in pixel space."""

	# The Blender 5.1 stubs omit the interface name argument.
	interface = gpu.types.GPUStageInterfaceInfo("snagtag_surface")  # type: ignore[call-arg]
	interface.smooth("VEC2", "pixel")
	info = gpu.types.GPUShaderCreateInfo()
	info.vertex_in(0, "VEC2", "corner")
	info.vertex_out(interface)
	info.fragment_out(0, "VEC4", "fragColor")
	info.push_constant("MAT4", "transform")
	info.push_constant("VEC4", "bounds")
	info.push_constant("VEC4", "style")
	info.push_constant("VEC4", "fill")
	info.push_constant("VEC4", "edge")
	info.vertex_source("""
		void main() {
			pixel = corner * (bounds.zw + style.z);
			gl_Position = transform * vec4(bounds.xy + pixel, 0.0, 1.0);
		}
	""")
	info.fragment_source("""
		void main() {
			float radius = style.x;
			if (pixel.y > 0.0 && ((style.w == -1.0 && pixel.x < 0.0) || (style.w == -2.0 && pixel.x > 0.0))) {
				radius *= 0.25;
			}
			vec2 d = abs(pixel) - bounds.zw + radius;
			float dist = length(max(d, vec2(0.0))) + min(max(d.x, d.y), 0.0) - radius;
			float border = smoothstep(-0.5, 0.5, dist + style.y);
			if (style.w > 0.0 && border > 0.0) {
				float angle = atan(pixel.y, pixel.x);
				float phase = sin(angle * style.w) * style.x / style.w;
				border *= smoothstep(-0.5, 0.5, phase);
			}
			fragColor = mix(fill, edge, border);
			fragColor.a *= 1.0 - smoothstep(-style.z, style.z, dist);
		}
	""")
	shader = gpu.shader.create_from_info(info)
	batch = batch_for_shader(shader, "TRI_STRIP", {"corner": [(-1, -1), (1, -1), (-1, 1), (1, 1)]})
	return shader, batch


class Canvas:
	"""A pixel-space draw pass. Text positions refer to the middle of a line, not the baseline."""

	def __init__(self, scale: float) -> None:
		self.scale = scale
		self._transform = gpu.matrix.get_projection_matrix() @ gpu.matrix.get_model_view_matrix()
		self._shader, self._batch = _quad()
		blf.disable(0, blf.SHADOW)

	@staticmethod
	def release() -> None:
		"""Release GPU resources on extension reload."""

		_quad.cache_clear()

	def box(
		self,
		low: Vector,
		high: Vector,
		radius: float,
		fill: Colour,
		edge: Colour | None = None,
		stroke: float = 1.0,
		feather: float = 0.65,
		dashes: int = 0,
		tight_corner: Literal["LEFT", "RIGHT"] | None = None,
	) -> None:
		"""Draw one antialiased rounded rectangle in pixels, optionally with an inset border."""

		w, h = (high.x - low.x) / 2, (high.y - low.y) / 2

		if w <= 0 or h <= 0:
			return

		shader = self._shader
		gpu.state.blend_set("ALPHA")
		shader.bind()
		shader.uniform_float("transform", self._transform)
		shader.uniform_float("bounds", (low.x + w, low.y + h, w, h))
		# Keep the shader within 128 bytes of push constants. Negative modes tighten one upper corner.
		mode = -1 if tight_corner == "LEFT" else -2 if tight_corner == "RIGHT" else dashes
		shader.uniform_float("style", (min(w, h, radius), stroke, feather, float(mode)))
		shader.uniform_float("fill", _framebuffer(fill))
		shader.uniform_float("edge", _framebuffer(edge or fill))
		self._batch.draw(shader)

	def surface(self, low: Vector, high: Vector, radius: float) -> None:
		"""Lift a floating surface a few pixels off the scene."""

		s = self.scale
		shift = Vector((0, -3 * s))
		self.box(low + shift, high + shift, radius, (0, 0, 0, 0.4), feather=10 * s)
		self.box(low, high, radius, Theme.SURFACE, Theme.EDGE, max(1, s))

	def text(self, text: str, size: float, colour: Colour, x: float, y: float, *, centre: bool = False) -> None:
		"""Draw once on whole pixels for crisp type even at fractional UI scales."""

		pixels = size * self.scale

		if centre:
			x -= TextWrap.width(text, pixels) / 2

		blf.size(0, pixels)
		blf.color(0, *colour)
		blf.position(0, round(x), round(y - 0.35 * pixels), 0)
		blf.draw(0, text)

	def status(self, status: Status, word: str, x: float, y: float) -> None:
		s = self.scale
		r, g, b, _ = StatusPalette.colour(status)
		background: Colour = (0.06 + 0.25 * r, 0.08 + 0.21 * g, 0.1 + 0.2 * b, 1)
		dot: Colour = (0.28 + 0.72 * r, 0.28 + 0.72 * g, 0.28 + 0.72 * b, 1)
		width = TextWrap.width(word, 11.5 * s) + 28 * s
		self.box(Vector((x, y - 10.5 * s)), Vector((x + width, y + 10.5 * s)), 10.5 * s, background)
		self.box(Vector((x + 8 * s, y - 3 * s)), Vector((x + 14 * s, y + 3 * s)), 3 * s, dot)
		self.text(word, 11.5, Theme.ink(status), x + 20 * s, y)
