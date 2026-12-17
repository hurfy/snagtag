"""A minimal PNG writer for shots: 8-bit RGBA, no Blender image data-blocks involved."""

import struct
import zlib
from pathlib import Path


class PngImage:
	"""RGBA pixels written as a PNG file.

	Parameters
	----------
	width, height : int
		Size in pixels.
	pixels : bytes
		RGBA, one byte a channel, bottom row first, as the GPU reads them back.
	"""

	_SIGNATURE = b"\x89PNG\r\n\x1a\n"
	_RGBA = 6

	def __init__(self, width: int, height: int, pixels: bytes) -> None:
		if len(pixels) != width * height * 4:
			raise ValueError(f"{width}x{height} RGBA needs {width * height * 4} bytes, got {len(pixels)}")

		self.width = width
		self.height = height
		self._pixels = pixels

	def write(self, path: Path) -> None:
		"""Write the image to ``path``, creating its folder."""

		stride = self.width * 4
		rows = (self._pixels[row * stride : (row + 1) * stride] for row in reversed(range(self.height)))
		raw = b"".join(b"\x00" + row for row in rows)

		header = struct.pack(">IIBBBBB", self.width, self.height, 8, self._RGBA, 0, 0, 0)
		data = self._chunk(b"IHDR", header) + self._chunk(b"IDAT", zlib.compress(raw)) + self._chunk(b"IEND", b"")

		path.parent.mkdir(parents=True, exist_ok=True)
		path.write_bytes(self._SIGNATURE + data)

	@staticmethod
	def _chunk(kind: bytes, body: bytes) -> bytes:
		return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
