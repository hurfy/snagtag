"""Rays and screen positions of a viewpoint, from the matrices the viewport drew it with."""

from mathutils import Matrix, Vector

from ..core import Viewpoint
from ..core.view import Matrix4, Vector2


class ViewGeometry:
	"""Maps between the pixels of a viewpoint and the scene, without a live viewport.

	Parameters
	----------
	viewpoint : Viewpoint
		Its view and window matrices and pixel size define the mapping.
	view_matrix : Matrix, optional
		A view matrix to use instead of the viewpoint's, for a turned view.
	"""

	def __init__(self, viewpoint: Viewpoint, view_matrix: Matrix | None = None) -> None:
		self.view_matrix = view_matrix if view_matrix is not None else self.matrix(viewpoint.view_matrix)
		self.window_matrix = self.matrix(viewpoint.window_matrix)
		self.size = viewpoint.size

		self._clip = self.window_matrix @ self.view_matrix
		self._unproject_window = self.window_matrix.inverted()
		self._world = self.view_matrix.inverted()
		self._axes = self._world.to_3x3()

	@property
	def forward(self) -> Vector:
		"""The direction the view looks in, world coordinates."""

		direction: Vector = self._axes @ Vector((0.0, 0.0, -1.0))
		return direction.normalized()

	def ray(self, pixel: Vector2) -> tuple[Vector, Vector]:
		"""Return where the ray through ``pixel`` starts, on the near clip plane, and its direction."""

		x, y = self._ndc(pixel)
		near = self._unproject(x, y, -1.0)

		# Compute directions before adding the world translation. Inverting the combined
		# projection loses pixels far from the origin, especially at a short near clip.
		middle = self._unproject(x, y, 0.0)
		return self._world @ near, (self._axes @ (middle - near)).normalized()

	def pixel(self, point: Vector) -> Vector2 | None:
		"""Return the pixel ``point`` is drawn at, None behind the eye."""

		clip = self._clip @ point.to_4d()

		if clip.w <= 0.0:
			return None

		width, height = self.size
		return ((clip.x / clip.w + 1.0) * width / 2, (clip.y / clip.w + 1.0) * height / 2)

	def pixel_size(self, point: Vector) -> float:
		"""Return how long a pixel is across the view at ``point``, which is before the eye, in scene units."""

		clip = self._clip @ point.to_4d()
		return 2.0 * clip.w / (self.window_matrix[0][0] * self.size[0])

	@staticmethod
	def matrix(values: Matrix4) -> Matrix:
		"""Return the matrix written row by row in ``values``."""

		return Matrix([values[row * 4 : row * 4 + 4] for row in range(4)])

	@staticmethod
	def values(matrix: Matrix) -> Matrix4:
		"""Return ``matrix`` row by row, as a viewpoint keeps it."""

		return tuple(matrix[row][column] for row in range(4) for column in range(4))

	def _ndc(self, pixel: Vector2) -> Vector2:
		width, height = self.size
		x, y = pixel
		return 2.0 * x / width - 1.0, 2.0 * y / height - 1.0

	def _unproject(self, x: float, y: float, depth: float) -> Vector:
		point = self._unproject_window @ Vector((x, y, depth, 1.0))
		result: Vector = point.xyz / point.w
		return result
