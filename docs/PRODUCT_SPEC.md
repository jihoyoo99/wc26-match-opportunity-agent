# Product Spec — World Cup 2026 Match Opportunity Agent

**Status:** Final for build
**Owner:** [Jiho Yoo]
**Last updated:** 2026-06-17
**One-liner:** A self-hosted full-stack app with an AI agent that, each day, projects which 2026 World Cup match slots your preferred teams are likely to occupy, anchors each against official FIFA face-value pricing, scores it, and emails you a short ranked digest with reasons and links when there's something new (the dashboard always reflects the latest run). You set it up in an interactive UI; it recommends; you buy.

---

## 1. Problem & why now

World Cup ticket value is a moving target. There is a match nearly every day across the US, Canada, and Mexico, and knockout matchups are not known in advance — who plays whom, where, and when is undetermined until earlier results are official. A generic "Round of 16" slot is cheap until a major team locks into it, then it jumps. Checking this manually every day across cities and possible matchups is tedious and easy to miss.

The tournament is already underway (group stage opened June 11, 2026; Final is July 19 at MetLife). The timing is acute: knockout rounds — where projection matters most — are days away, with little runway to accumulate long price histories. The product therefore leans on signals that work immediately (matchup appeal, stage, price-vs-face-value, projected slot probability) rather than long historical trends.

## 2. Goals

- Let a user set up the agent in a clean interactive UI and see results immediately.
- Surface, each day by email, the handful of match opportunities most worth acting on for the user's preferred teams, anywhere across the three host nations.
- Make the knockout-slot projection legible: which team is likely to fill a slot, and how confident the estimate is.
- Anchor every opportunity to a real price reference (FIFA face value by category), clearly labeled as an estimate.
- Explain each recommendation in one line so it can be trusted at a glance.
- Keep a human firmly in the loop. The agent never purchases.

## 3. Non-goals (explicitly out of scope for v1)

- Automated checkout or any purchase action.
- Scraping resale sites; FIFA marketplace access (login-gated, no API).
- Live seat-level inventory ("two seats together in section X").
- Full probabilistic bracket Monte Carlo simulation.
- A hosted multi-tenant SaaS with user accounts (this is a self-hosted, forkable app).
- SMS delivery (deferred; see limitations).
- Geographic-proximity weighting (deferred; see future features).

## 4. Users & how they access it

A self-hosted, open-source tool. The primary user runs their own instance (locally or deployed to a free/low-cost host) with their own API keys and preferences. Anyone else who wants it forks the repo and runs their own copy. A single deployed instance also serves as a public read-only demo, so visitors can see real output without setting anything up.

## 5. User flow

1. **Set up in the UI (optional but easy).** Open the app, optionally describe in plain English what you care about (teams, budget, whether matchup matters more than price). Equivalent structured controls (team chips, max price, a price-vs-matchup slider, your email) are editable directly. Leave it all blank and it defaults to FIFA nation rankings.
2. **Preview live.** Hit Preview and the agent re-runs against the latest data and re-ranks the dashboard immediately, so you see the effect of your choices.
3. **Save & schedule.** Save your preferences and the daily email is scheduled.
4. **Receive a digest by email when there's something new.** The agent runs on a daily schedule; a ranked, explained digest (a link per item) is emailed only when a new opportunity appears — so you aren't nudged about the same slot twice. The dashboard always reflects the latest run, even on a day with nothing new.
5. **Decide and buy manually.** The agent never buys; each item links out to FIFA to verify the real price.

## 6. Features (in scope for v1)

- **Interactive setup UI:** plain-language input + structured controls; changes reflected on demand via Preview.
- **Dashboard:** ranked opportunity cards showing match (or projected slot), venue/city/country, stage, projected team + confidence, estimated price vs face anchor, score, one-line reason, and a verify-on-FIFA link.
- **Email digest:** the ranked *new* opportunities, emailed on the daily schedule only when there's something new (deduped per slot + team, so an unchanged slot stays quiet; the dashboard always shows the latest run).
- **Knockout-slot projection:** map fixed physical slots (match number, stadium, date) to the user's teams via bracket structure + a probability estimate from live standings.
- **Opportunity scoring (location-agnostic):** combines matchup appeal, stage, price-vs-anchor, and slot probability, weighted by the user's matchup-vs-price preference. No geographic weighting in v1.
- **Estimated pricing** anchored to FIFA face value, always labeled as an estimate, behind a swappable provider interface.
- **History** persisted across runs so trends can develop over the tournament.
- **Public read-only demo:** a `DEMO_MODE` instance that shows the setup panel **read-only and prepopulated** with the preferences behind the latest run, alongside the ranked cards from that same stored run — so the panel and cards always agree. A visit serves the stored snapshot; it never triggers a live agent or LLM call.

## 7. Data & the honest price decision

- **Match data:** live and real (openfootball no-key JSON and/or API-Football free tier).
- **Price anchor:** FIFA published face-value categories (Cat 1–4), seeded as reference data.
- **Resale "current price":** delivered through a swappable `PriceProvider`. The shipped default `EstimatedPriceProvider` computes face value × a transparent premium (stage, matchup appeal, days-to-match, slot probability) and labels every output as an estimate. A `LivePriceProvider` (a real feed, once available) can replace it with no other changes.

This is a deliberate tradeoff driven by the one-day constraint and by SeatGeek closing self-serve API access. It preserves the project's reasoning value (which never depended on live prices) while keeping the build shippable.

## 8. Success metrics

- The app runs locally and deployed; Preview re-ranks on demand; the daily email sends on schedule without manual help.
- Every item carries a correct price anchor, a projection with a confidence figure, and a one-line reason.
- Spot-check: projected slot probabilities move sensibly as real results arrive.
- Qualitative: the user would act on at least one surfaced opportunity. Each digest is logged for later review.

## 9. Risks & limitations (state honestly in the README)

- **Not live resale prices.** v1 anchors to FIFA face value and estimates a premium; it does not track live secondary listings.
- **Validity caveat.** Tickets bought outside official FIFA platforms may be cancelled unless transferred via FIFA's official transfer feature; FIFA's own resale is often cheapest but login-gated with no API. The digest reminds the user to verify on FIFA.
- **Projections are estimates, not guarantees.** Buying a knockout ticket early bets your team reaches that slot.
- **Thin price history.** Mid-tournament start means early scoring leans on absolute-vs-face rather than trend.

## 10. Future features (post-v1)

Geographic-proximity preference ("prioritize matches within X of [location]"); SMS delivery (requires paid Twilio + A2P 10DLC registration, ~10–15 days); a drop-in `LivePriceProvider`; richer probabilistic bracket simulation; optional hosted multi-user version.
