"""Knockout-slot projection.

Physical slots (match number, stadium, date) are fixed; only team assignment
is unknown. Estimates group-finish probabilities from standings and maps them
through the published bracket. Deterministic — the LLM does none of this math.
"""

from app.projection.projector import (
    FinishProbabilities,
    group_finish_probabilities,
    parse_placeholder,
    project,
)

__all__ = [
    "FinishProbabilities",
    "group_finish_probabilities",
    "parse_placeholder",
    "project",
]
