"""Scoring.

Pure function combining matchup appeal, stage weight, price-vs-anchor ratio,
and slot probability, weighted by the user's matchup-vs-price preference. No
geographic term in v1. Output: 0-100 score + component breakdown.
"""
