"""Pricing: face-value anchors by stage/category + the premium estimate."""

import pytest

from app.models import Match
from app.pricing import EstimatedPriceProvider, PriceContext


@pytest.fixture
def provider():
    return EstimatedPriceProvider()


def _group_match(home, away):
    return Match(
        match_number=1, round="Matchday 1", group="Group A", home_team=home, away_team=away
    )


def _knockout(round_name):
    return Match(match_number=73, round=round_name, home_team="Winner Group A", away_team="2B")


# --- Face-value anchors -----------------------------------------------------


def test_non_host_group_anchor(provider):
    # Croatia (0.8) vs Cameroon (default) -> no host, no top-tier -> base group.
    assert provider.get_anchor(_group_match("Croatia", "Cameroon"), "cat1") == 500
    assert provider.get_anchor(_group_match("Croatia", "Cameroon"), "cat4") == 90


def test_marquee_group_anchor_for_host(provider):
    # Mexico is a host nation -> marquee group row.
    assert provider.get_anchor(_group_match("Mexico", "Cameroon"), "cat1") == 2000


def test_marquee_group_anchor_for_top_tier(provider):
    # Brazil is top-tier (strength 1.0) -> marquee group row.
    assert provider.get_anchor(_group_match("Croatia", "Brazil"), "cat2") == 1300


def test_knockout_anchors_by_stage(provider):
    assert provider.get_anchor(_knockout("Round of 16"), "cat1") == 900
    assert provider.get_anchor(_knockout("Round of 32"), "cat2") == 480
    assert provider.get_anchor(_knockout("Quarter-finals"), "cat3") == 650
    assert provider.get_anchor(_knockout("Semi-finals"), "cat1") == 3000
    assert provider.get_anchor(_knockout("Third-place play-off"), "cat4") == 220
    assert provider.get_anchor(_knockout("Final"), "cat1") == 7000


def test_missing_category_falls_back_to_cat1(provider):
    assert provider.get_anchor(_knockout("Final"), "cat9") == 7000


# --- Premium estimate -------------------------------------------------------


def test_known_inputs_give_known_estimate(provider):
    est = provider.get_estimated_price(
        _knockout("Round of 16"),
        PriceContext(matchup_appeal=1.0, slot_probability=1.0, days_to_match=0),
    )
    # stage_weight(R16)=0.65; scarcity(0 days)=1.0
    # premium = 1 + 0.8*0.65 + 0.7*1.0 + 0.4*1.0 + 0.3*1.0 = 2.92
    # R16 face range = Cat4..Cat1 = 200..900; estimate = face * premium
    assert est.premium == pytest.approx(2.92)
    assert est.face_value_low == 200
    assert est.face_value_high == 900
    assert est.estimated_price_low == pytest.approx(584.0)
    assert est.estimated_price_high == pytest.approx(2628.0)
    assert est.is_estimate is True
    assert est.currency == "USD"


def test_estimate_over_anchor_equals_premium(provider):
    # This ratio is exactly what scoring consumes as price_vs_anchor (and it is
    # the same at both ends of the range).
    est = provider.get_estimated_price(
        _knockout("Quarter-finals"),
        PriceContext(matchup_appeal=0.6, slot_probability=0.5, days_to_match=15),
    )
    assert est.estimated_price_high / est.face_value_high == pytest.approx(est.premium)
    assert est.estimated_price_low / est.face_value_low == pytest.approx(est.premium)


def test_scarcity_raises_estimate_as_match_approaches(provider):
    ctx_far = PriceContext(matchup_appeal=0.5, slot_probability=1.0, days_to_match=40)
    ctx_near = PriceContext(matchup_appeal=0.5, slot_probability=1.0, days_to_match=0)
    far = provider.get_estimated_price(_knockout("Round of 16"), ctx_far)
    near = provider.get_estimated_price(_knockout("Round of 16"), ctx_near)
    assert near.premium > far.premium
    # 40 days is past the 30-day horizon -> zero scarcity contribution.
    assert far.premium == pytest.approx(1.0 + 0.8 * 0.65 + 0.7 * 0.5 + 0.0 + 0.3 * 1.0)


def test_estimate_is_always_flagged(provider):
    est = provider.get_estimated_price(_group_match("Mexico", "Brazil"), PriceContext())
    assert est.is_estimate is True
