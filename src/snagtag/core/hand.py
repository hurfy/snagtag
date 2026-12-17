"""A drag of the cursor turned into stroke points the way Blender's Annotate tool does it."""

import math

from .view import Vector2


class HandStroke:
	"""Collects the cursor positions of a drag into the points of a stroke, like Annotate.

	A point is kept once the cursor has moved past the jitter of the hand. Each new point smooths the three before
	it, the nearest the most. A steady hand, Annotate's Shift stabilizer, instead waits for the cursor to leave a
	radius and then follows it only part of the way.

	Parameters
	----------
	smoothing : float
		From 0, the points as drawn, to 1; Annotate's own is 0.5.
	"""

	MANHATTAN = 1
	EUCLIDEAN = 2
	STEADY_RADIUS = 35
	STEADY_FACTOR = 0.75

	def __init__(self, smoothing: float) -> None:
		self._smoothing = max(0.0, min(1.0, smoothing))
		self._points: list[Vector2] = []

	@property
	def points(self) -> list[Vector2]:
		"""The stroke so far, in the pixels the cursor moved in."""

		return list(self._points)

	def move(self, pixel: Vector2, steady: bool = False) -> None:
		"""Take the cursor at ``pixel``; ``steady`` while the stabilizer is held."""

		if not self._points:
			self._points.append(pixel)
			return

		last = self._points[-1]
		dx = int(abs(pixel[0] - last[0]))
		dy = int(abs(pixel[1] - last[1]))

		if steady:
			if dx * dx + dy * dy > self.STEADY_RADIUS * self.STEADY_RADIUS:
				self._points.append(self._lerp(pixel, last, min(self.STEADY_FACTOR, 0.995)))

			return

		if (dx > self.MANHATTAN and dy > self.MANHATTAN) or dx * dx + dy * dy > self.EUCLIDEAN * self.EUCLIDEAN:
			self._points.append(pixel)

			for back in range(3):
				self._smooth(len(self._points) - back, self._smoothing * (3 - back) / 3)

	def _smooth(self, end: int, influence: float) -> None:
		"""Pull the point before ``end - 1`` towards the average of up to four points ending there."""

		if len(self._points) < 3 or end < 3 or influence == 0.0:
			return

		near = self._points[max(0, end - 4) : end]
		average = (math.fsum(x for x, _ in near) / len(near), math.fsum(y for _, y in near) / len(near))
		self._points[end - 2] = self._lerp(self._points[end - 2], average, influence)

	@staticmethod
	def _lerp(start: Vector2, end: Vector2, factor: float) -> Vector2:
		return (start[0] + (end[0] - start[0]) * factor, start[1] + (end[1] - start[1]) * factor)
