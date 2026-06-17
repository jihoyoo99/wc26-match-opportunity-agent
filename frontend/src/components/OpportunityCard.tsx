// A single ranked opportunity, rendered as a card. Everything shown here is
// already computed by the backend (score, probability, prices, the one-line
// reason) — this component only formats and lays it out.

import { Calendar, Check, ExternalLink, MapPin } from "lucide-react";

import type { Opportunity } from "../lib/types";
import { formatDate, formatMoneyRange, formatPlace } from "../lib/format";

function ScoreRing({ score }: { score: number }) {
  const r = 18;
  const circumference = 2 * Math.PI * r;
  const rounded = Math.round(score);
  const fraction = Math.max(0, Math.min(100, score)) / 100;
  return (
    <svg
      width="46"
      height="46"
      viewBox="0 0 46 46"
      className="shrink-0"
      role="img"
      aria-label={`Score ${rounded} of 100`}
    >
      <circle cx="23" cy="23" r={r} fill="none" stroke="var(--color-line)" strokeWidth="4" />
      <circle
        cx="23"
        cy="23"
        r={r}
        fill="none"
        stroke="var(--color-pitch-600)"
        strokeWidth="4"
        strokeLinecap="round"
        strokeDasharray={`${(circumference * fraction).toFixed(1)} ${circumference.toFixed(1)}`}
        transform="rotate(-90 23 23)"
      />
      <text
        x="23"
        y="27"
        textAnchor="middle"
        fontSize="15"
        fontWeight="500"
        fill="var(--color-ink)"
        className="tabular"
      >
        {rounded}
      </text>
    </svg>
  );
}

export default function OpportunityCard({ o, index = 0 }: { o: Opportunity; index?: number }) {
  const isConfirmed = o.probability >= 0.999;
  const pct = Math.round(o.probability * 100);
  const place = formatPlace(o.venue, o.location);
  const date = formatDate(o.date);

  const confidenceLabel = isConfirmed
    ? o.teams.length >= 2
      ? "Confirmed fixture · two of your teams"
      : "Confirmed fixture"
    : `${o.projected_team ?? "Your team"} likely to fill this slot`;

  return (
    <article
      className="animate-rise rounded-2xl border border-line bg-surface p-5 transition-colors hover:border-line-strong"
      style={{ animationDelay: `${Math.min(index, 8) * 35}ms` }}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <span className="inline-flex rounded-md border border-pitch-100 bg-pitch-50 px-2.5 py-0.5 text-[12px] text-pitch-700">
            {o.round}
          </span>
          <h3 className="mt-2 text-[16px] font-medium leading-snug">
            {o.match_label}
            {!isConfirmed && (
              <span className="ml-1.5 text-[11px] font-normal text-ink-mute">· projected</span>
            )}
          </h3>
        </div>
        <ScoreRing score={o.score} />
      </div>

      {(place || date) && (
        <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1.5 text-[13px] text-ink-soft">
          {place && (
            <span className="inline-flex items-center gap-1.5">
              <MapPin className="h-4 w-4 text-ink-mute" aria-hidden />
              {place}
            </span>
          )}
          {date && (
            <span className="inline-flex items-center gap-1.5">
              <Calendar className="h-4 w-4 text-ink-mute" aria-hidden />
              {date}
            </span>
          )}
        </div>
      )}

      <div className="mt-3.5">
        <div className="mb-1.5 flex items-center justify-between text-[13px]">
          <span className="inline-flex items-center gap-1.5 text-ink-soft">
            {isConfirmed && <Check className="h-3.5 w-3.5 text-pitch-700" aria-hidden />}
            {confidenceLabel}
          </span>
          <span className="tabular font-medium">{isConfirmed ? "100%" : `${pct}%`}</span>
        </div>
        <div className="h-1.5 w-full overflow-hidden rounded-full bg-line">
          <div
            className="h-full rounded-full bg-pitch-500"
            style={{ width: `${isConfirmed ? 100 : pct}%` }}
          />
        </div>
      </div>

      <div className="mt-3.5 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[13px]">
        <span className="tabular text-ink-mute">
          Face {formatMoneyRange(o.face_value_low, o.face_value_high)}
        </span>
        <span className="tabular font-medium">
          Est. {formatMoneyRange(o.estimated_price_low, o.estimated_price_high)}
        </span>
        {o.is_estimate && (
          <span className="rounded-md border border-line bg-paper px-1.5 py-0.5 text-[11px] text-ink-mute">
            estimate
          </span>
        )}
      </div>

      <p className="mt-3 text-[13px] leading-relaxed text-ink-soft">{o.reason}</p>

      <a
        href={o.link}
        target="_blank"
        rel="noreferrer"
        className="mt-3 inline-flex items-center gap-1.5 rounded text-[13px] text-pitch-700 transition-colors hover:text-pitch-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pitch-500/40 focus-visible:ring-offset-2 focus-visible:ring-offset-surface"
      >
        Verify on FIFA
        <ExternalLink className="h-3.5 w-3.5" aria-hidden />
      </a>
    </article>
  );
}
