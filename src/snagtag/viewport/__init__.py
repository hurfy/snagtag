"""The 3D viewport: its viewpoint, the geometry of its rays and the snags drawn over it."""

from .overlay import SnagOverlay
from .reader import ViewpointReader

__all__ = ["SnagOverlay", "ViewpointReader", "register", "unregister"]


def register() -> None:
	"""Show the snags over the viewports."""

	SnagOverlay.register()


def unregister() -> None:
	"""Undo ``register``."""

	SnagOverlay.unregister()
