"""load_live resilience: TTL cache + graceful fallback to the bundled snapshot.

No real network — a fake httpx-style client stands in.
"""

from app.ingest import load_live
from app.ingest.openfootball import _reset_live_cache


class _FailingClient:
    def get(self, url):  # noqa: ARG002 - signature must match httpx.Client.get
        raise RuntimeError("feed unreachable")


class _Response:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


class _OkClient:
    def __init__(self, payload):
        self._payload = payload
        self.calls = 0

    def get(self, url):  # noqa: ARG002
        self.calls += 1
        return _Response(self._payload)


def test_falls_back_to_bundled_snapshot_when_fetch_fails():
    _reset_live_cache()
    data = load_live(client=_FailingClient(), ttl_seconds=0)
    # The real bundled snapshot (104 matches) — never an empty result.
    assert len(data.matches) == 104
    _reset_live_cache()


def test_caches_within_ttl_so_preview_does_not_refetch():
    _reset_live_cache()
    client = _OkClient({"name": "World Cup 2026", "matches": []})
    load_live(client=client, ttl_seconds=10_000)
    load_live(client=client, ttl_seconds=10_000)
    assert client.calls == 1  # second call served from the cache
    _reset_live_cache()


def test_serves_last_good_when_a_later_fetch_fails():
    _reset_live_cache()
    ok = _OkClient({"name": "World Cup 2026", "matches": []})
    load_live(client=ok, ttl_seconds=0)  # populate cache (ttl 0 => always revalidate)
    stale = load_live(client=_FailingClient(), ttl_seconds=0)  # fetch fails -> last good
    assert stale is not None and stale.matches == []
    _reset_live_cache()
