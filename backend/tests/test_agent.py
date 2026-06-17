"""The agent produces team-centric, ranked, filtered opportunities."""

from datetime import date
from pathlib import Path

import pytest

from app.agent import run_preview
from app.agent.graph import _default_teams
from app.ingest import load_fixture
from app.models import Group, Preferences, Standing, TournamentData

FIXTURE = Path(__file__).parent / "fixtures" / "worldcup_2026_sample.json"
TODAY = date(2026, 6, 17)


@pytest.fixture
def tournament():
    return load_fixture(FIXTURE)


def _run(tournament, **prefs):
    return run_preview(Preferences(**prefs), tournament=tournament, today=TODAY)


def test_surfaces_brazil_group_and_knockout_slots(tournament):
    opps = _run(tournament, teams=["Brazil"])
    assert opps  # non-empty
    assert all(o.projected_team == "Brazil" for o in opps)
    slot_ids = {o.slot_id for o in opps}
    assert "M5" in slot_ids   # upcoming group game Brazil vs Cameroon
    assert "M73" in slot_ids  # Round of 16, "Winner Group A"


def test_results_are_sorted_by_score_descending(tournament):
    opps = _run(tournament, teams=["Brazil"])
    scores = [o.score for o in opps]
    assert scores == sorted(scores, reverse=True)


def test_group_opportunity_is_certain_knockout_is_not(tournament):
    opps = {o.slot_id: o for o in _run(tournament, teams=["Brazil"])}
    assert opps["M5"].probability == 1.0
    assert 0.0 < opps["M73"].probability < 1.0


def test_played_group_matches_are_excluded(tournament):
    # Brazil's MD1 (M1) and MD2 (M3) games are played; only the unplayed M5 shows.
    group_slots = {o.slot_id for o in _run(tournament, teams=["Brazil"]) if o.probability == 1.0}
    assert group_slots == {"M5"}


def test_case_insensitive_team_match(tournament):
    assert _run(tournament, teams=["brazil"])  # lowercase still matches "Brazil"


def test_max_price_filters_out_everything_cheap(tournament):
    assert _run(tournament, teams=["Brazil"], max_price=1.0) == []


def test_high_max_price_keeps_opportunities(tournament):
    assert len(_run(tournament, teams=["Brazil"], max_price=100_000.0)) >= 1


def test_no_teams_defaults_to_a_ranked_nonempty_list(tournament):
    # Spec: blank preferences default to top-ranked nations, not an empty list.
    opps = _run(tournament, teams=[])
    assert opps
    scores = [o.score for o in opps]
    assert scores == sorted(scores, reverse=True)


def test_default_teams_picks_the_strongest_present():
    g1 = ["Brazil", "Argentina", "France", "Spain", "Germany", "England"]  # all 1.0
    g2 = ["Croatia", "Netherlands", "Senegal", "Cameroon", "Ghana", "Australia"]  # 0.8/0.6/0.5
    data = TournamentData(
        groups=[
            Group(name="A", standings=[Standing(team=t) for t in g1]),
            Group(name="B", standings=[Standing(team=t) for t in g2]),
        ]
    )
    top = _default_teams(data)
    assert len(top) == 8
    # Six 1.0-tier nations (alphabetical on the strength tie) then the two 0.8s.
    assert top == [
        "Argentina", "Brazil", "England", "France", "Germany", "Spain",
        "Croatia", "Netherlands",
    ]
    # The 0.6/0.5 minnows are excluded.
    assert "Senegal" not in top and "Cameroon" not in top


def test_opportunity_carries_price_and_reason(tournament):
    opp = next(o for o in _run(tournament, teams=["Brazil"]) if o.slot_id == "M73")
    assert opp.face_value_low > 0
    assert opp.face_value_high >= opp.face_value_low
    assert opp.estimated_price_high > 0
    assert opp.is_estimate is True
    assert opp.reason
    assert opp.link.startswith("https://")
    assert opp.round == "Round of 16"
    # Single-team opportunity still carries a one-element teams list.
    assert [t.team for t in opp.teams] == ["Brazil"]


def test_projected_slot_labeled_by_slot_not_teams(tournament):
    opps = {o.slot_id: o for o in _run(tournament, teams=["Brazil"])}
    # Confirmed group match keeps "TeamA vs TeamB".
    assert opps["M5"].match_label == "Brazil vs Cameroon"
    assert opps["M5"].location == ""  # no venue for M5 in the fixture
    # Projected knockout slot: labeled by round + venue, not by (uncertain) teams.
    ko = opps["M73"]
    assert ko.match_label == "Round of 16 - Los Angeles"
    assert ko.location == "Los Angeles, USA"
    assert any(t.team == "Brazil" for t in ko.teams)  # candidates still in body


def test_shared_match_is_one_card_listing_both_teams(tournament):
    all_opps = _run(tournament, teams=["Brazil", "Cameroon"])
    # The unplayed group match Brazil vs Cameroon (M5) is a single card.
    m5_cards = [o for o in all_opps if o.slot_id == "M5"]
    assert len(m5_cards) == 1
    assert {t.team for t in m5_cards[0].teams} == {"Brazil", "Cameroon"}
    assert all(t.probability == 1.0 for t in m5_cards[0].teams)  # confirmed match


def test_shared_knockout_slot_keeps_each_teams_odds(tournament):
    # Brazil and Cameroon both sit in Group A, so both contest "Winner Group A"
    # (M73) with different odds — kept explicit, not blended into one number.
    opps = {o.slot_id: o for o in _run(tournament, teams=["Brazil", "Cameroon"])}
    probs = {t.team: t.probability for t in opps["M73"].teams}
    assert set(probs) == {"Brazil", "Cameroon"}
    assert probs["Brazil"] != probs["Cameroon"]
    assert all(0.0 < p < 1.0 for p in probs.values())
