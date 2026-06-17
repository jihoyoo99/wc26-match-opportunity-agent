# Live data source — openfootball worldcup.json (2026)

Findings from the step 8.5a bracket spike, validated against live data on
2026-06-17. This is the reference the live-data adapter (8.5b–d) is built to.

## Source & pinning

- URL: `https://raw.githubusercontent.com/openfootball/worldcup.json/<ref>/2026/worldcup.json`
- **Pin to a commit SHA, not `master`**, so the schema can't drift under us:
  `3d9e44b3244737b74277c66d454a71a62aa1e361` (committed 2026-06-17).
- Recorded snapshot for offline tests: `backend/tests/fixtures/openfootball_2026_live.json`
  (104 matches). Tests never hit the network.
- Reliability: real, complete, reachable — but a community file with no API SLA.
  The agent fetches live with an **automatic fallback to the bundled fixture**,
  caches the last good fetch, and labels staleness. Deploy never depends on the
  feed being up.

## Schema (differs from the older `rounds[]` format)

Top level is `{ "name", "matches": [...] }` — a **flat match list**, each with:
`round` (string), `date`, `time`, `team1`, `team2`, `group` (null for knockout),
`score` (`{ ft: [h,a], ht: [...] }` when played), `ground` (one string, e.g.
`"Boston (Foxborough)"` — no separate stadium/city/country), plus `goals1/2`
(scorer lists; unused, and the only fields with encoding cruft).

## Implicit match numbering (validated, 0 unresolved refs)

Matches carry **no `num` field**; the number is the 1-indexed array position:

| Round | Match numbers |
|---|---|
| Group stage | 1–72 |
| Round of 32 | 73–88 |
| Round of 16 | 89–96 |
| Quarter-final | 97–100 |
| Semi-final | 101–102 |
| Third place | 103 |
| Final | 104 |

The adapter must assign these positional numbers so the knockout references below
resolve. All 32 `W`/`L` references resolve to an earlier match under this scheme.

## Placeholder grammar (two kinds)

- **Group-fed (Round of 32 only):** `1X` = winner of group X, `2X` = runner-up of
  group X, `3A/B/C/D/F` = one of the best third-placed teams from those groups.
- **Match-fed (Round of 16 → Final):** `W<n>` = winner of match n, `L<n>` = loser
  of match n (used by the third-place match).

## v1 projection scope

Project **group matches** (certain) + **Round-of-32 winner/runner-up slots**
(`1X`/`2X`) from group-finish probabilities. This covers every real team with at
least their group games plus one knockout slot.

Deferred to a documented post-launch enhancement, both shown with a transparent
note in the UI and digest:
- **Best-third slots** (`3A/B/C/D/F`) — most conditional, roughest odds.
- **Match-chained rounds** (Round of 16 → Final, the `W<n>`/`L<n>` slots) —
  require recursive win-chains whose probability compounds and gets highly
  conditional; same trustworthiness rationale as best-thirds.
