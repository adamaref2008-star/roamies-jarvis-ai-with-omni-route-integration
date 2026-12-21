"""core/study — the study assistant: the lecture library, Recall (flashcards,
spaced repetition, mastery), Professor (teaching from your lectures) and
Examiner (mock exams). Everything is stored on this PC in memory/study/."""
from pathlib import Path

DIR = Path(__file__).resolve().parent.parent.parent / "memory" / "study"
