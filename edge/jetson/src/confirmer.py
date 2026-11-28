"""Require N matching hits in last W frames before posting an alert."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass


@dataclass
class ConfirmedEvent:
    species: str
    confidence: float


class FrameConfirmer:
    def __init__(self, need: int = 4, window: int = 5, min_confidence: float = 0.75):
        self.need = need
        self.window = window
        self.min_confidence = min_confidence
        self._buf: deque[str | None] = deque(maxlen=window)
        self._last_emitted: str | None = None

    def update(self, species: str | None, confidence: float) -> ConfirmedEvent | None:
        if species is None or confidence < self.min_confidence:
            self._buf.append(None)
            return None

        self._buf.append(species)
        count = sum(1 for s in self._buf if s == species)
        if count < self.need:
            return None

        if self._last_emitted == species:
            return None

        self._last_emitted = species
        return ConfirmedEvent(species=species, confidence=confidence)

    def reset_presence(self) -> None:
        if all(s is None for s in self._buf):
            self._last_emitted = None
