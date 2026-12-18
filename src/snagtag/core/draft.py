"""The message being typed in a snag's chat, with the place where the next letter goes."""

from dataclasses import dataclass


@dataclass
class ChatDraft:
	"""Text typed letter by letter, edited at the caret.

	Attributes
	----------
	text : str
		The message so far; line breaks stay.
	caret : int
		Where the next letter goes, from 0 before the first letter to ``len(text)`` after the last.
	"""

	text: str = ""
	caret: int = 0

	def type(self, letters: str) -> None:
		"""Insert ``letters`` at the caret; Windows line breaks become plain ones, tabs become spaces."""

		letters = letters.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
		self.text = self.text[: self.caret] + letters + self.text[self.caret :]
		self.caret += len(letters)

	def back(self, word: bool = False) -> None:
		"""Delete the letter before the caret, or the word before it with ``word``."""

		start = self._word_start() if word else max(0, self.caret - 1)
		self.text = self.text[:start] + self.text[self.caret :]
		self.caret = start

	def forward(self) -> None:
		"""Delete the letter after the caret."""

		self.text = self.text[: self.caret] + self.text[self.caret + 1 :]

	def move(self, step: int) -> None:
		"""Move the caret ``step`` letters, back when negative; it stops at either end."""

		self.caret = max(0, min(len(self.text), self.caret + step))

	def home(self) -> None:
		"""Move the caret to the start of its line."""

		self.caret = self.text.rfind("\n", 0, self.caret) + 1

	def end(self) -> None:
		"""Move the caret to the end of its line."""

		found = self.text.find("\n", self.caret)
		self.caret = len(self.text) if found < 0 else found

	def take(self) -> str:
		"""Return the message without blank edges and empty the draft."""

		message = self.text.strip()
		self.text, self.caret = "", 0
		return message

	def _word_start(self) -> int:
		start = self.caret

		while start > 0 and self.text[start - 1].isspace():
			start -= 1

		while start > 0 and not self.text[start - 1].isspace():
			start -= 1

		return start
