"""POST /preview end-to-end via the test client (runs the agent, no network)."""


def test_preview_returns_opportunities(client):
    resp = client.post("/preview", json={"teams": ["Brazil"]})
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert data  # the bundled sample has Brazil opportunities

    first = data[0]
    assert first["projected_team"] == "Brazil"
    for key in (
        "slot_id", "match_label", "round", "score",
        "face_value_low", "face_value_high",
        "estimated_price_low", "estimated_price_high",
        "is_estimate", "reason", "link",
    ):
        assert key in first
    assert first["is_estimate"] is True


def test_structured_controls_override_parsed_text(client):
    # Text says Argentina, but the explicit team chip says Brazil — chip wins.
    resp = client.post(
        "/preview",
        json={"raw_text": "I only care about Argentina", "teams": ["Brazil"]},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data
    assert all(o["projected_team"] == "Brazil" for o in data)


def test_max_price_filters_results(client):
    resp = client.post("/preview", json={"teams": ["Brazil"], "max_price": 1.0})
    assert resp.status_code == 200
    assert resp.json() == []


def test_empty_body_defaults_to_top_nations(client):
    # Blank preferences should default to top-ranked nations, not return [].
    resp = client.post("/preview", json={})
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert data  # non-empty
    scores = [o["score"] for o in data]
    assert scores == sorted(scores, reverse=True)
