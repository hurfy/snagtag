"""The smooth move of a viewport's view to a snag's viewpoint, without Blender."""

import math

from .view import Quaternion, ViewPose


class ViewTween:
	"""The poses between two views, eased in and out.

	Parameters
	----------
	start, end : ViewPose
		Where the move starts and ends.
	"""

	def __init__(self, start: ViewPose, end: ViewPose) -> None:
		self._start = start
		self._end = end

	def at(self, progress: float) -> ViewPose:
		"""Return the pose ``progress`` of the way through the move, 0 at the start and 1 or more at the end."""

		if progress >= 1.0:
			return self._end

		if progress <= 0.0:
			return self._start

		eased = progress * progress * (3.0 - 2.0 * progress)
		start, end = self._start, self._end
		x, y, z = (a + (b - a) * eased for a, b in zip(start.location, end.location, strict=True))

		return ViewPose(
			location=(x, y, z),
			rotation=self._slerp(start.rotation, end.rotation, eased),
			distance=start.distance * (end.distance / start.distance) ** eased,
			lens=start.lens + (end.lens - start.lens) * eased,
		)

	@staticmethod
	def _slerp(start: Quaternion, end: Quaternion, part: float) -> Quaternion:
		dot = sum(a * b for a, b in zip(start, end, strict=True))

		if dot < 0.0:
			end = (-end[0], -end[1], -end[2], -end[3])
			dot = -dot

		if dot > 0.9995:
			mixed = [a + (b - a) * part for a, b in zip(start, end, strict=True)]
		else:
			angle = math.acos(dot)
			first = math.sin((1.0 - part) * angle) / math.sin(angle)
			second = math.sin(part * angle) / math.sin(angle)
			mixed = [first * a + second * b for a, b in zip(start, end, strict=True)]

		length = math.sqrt(sum(value * value for value in mixed))
		w, x, y, z = (value / length for value in mixed)
		return (w, x, y, z)
