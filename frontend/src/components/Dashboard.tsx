// The right pane: a header plus one of four states — loading skeletons, an
// error with a retry, an empty state that explains the default behaviour, or
// the ranked list of opportunity cards.

import { CircleAlert, Info, Loader2, RotateCw, SearchX } from "lucide-react";

import type { Opportunity } from "../lib/types";
import OpportunityCard from "./OpportunityCard";

interface DashboardProps {
  opportunities: Opportunity[] | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
  /** Formatted date of the stored run, shown in the read-only demo. */
  asOf?: string;
}

function CardSkeleton() {
  return (
    <div className="rounded-2xl border border-line bg-surface p-5">
      <div className="flex items-start justify-between">
        <div className="space-y-2.5">
          <div className="h-5 w-24 animate-pulse rounded-md bg-line/70" />
          <div className="h-5 w-52 animate-pulse rounded bg-line/70" />
        </div>
        <div className="h-11 w-11 animate-pulse rounded-full bg-line/70" />
      </div>
      <div className="mt-4 flex gap-4">
        <div className="h-3.5 w-44 animate-pulse rounded bg-line/70" />
        <div className="h-3.5 w-24 animate-pulse rounded bg-line/70" />
      </div>
      <div className="mt-4 h-1.5 w-full animate-pulse rounded-full bg-line/70" />
      <div className="mt-4 h-3.5 w-full animate-pulse rounded bg-line/70" />
      <div className="mt-2 h-3.5 w-2/3 animate-pulse rounded bg-line/70" />
    </div>
  );
}

function EmptyState() {
  return (
    <div className="rounded-2xl border border-line bg-surface p-8 text-center">
      <SearchX className="mx-auto h-6 w-6 text-ink-mute" aria-hidden />
      <p className="mt-3 text-sm font-medium text-ink">No matches cleared your filters</p>
      <p className="mx-auto mt-1.5 max-w-sm text-[13px] leading-relaxed text-ink-mute">
        Try raising your max price, or remove a team. With no teams set, the
        agent ranks FIFA's top-ranked nations.
      </p>
    </div>
  );
}

function ErrorState({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="rounded-2xl border border-line bg-surface p-8 text-center">
      <CircleAlert className="mx-auto h-6 w-6 text-ink-mute" aria-hidden />
      <p className="mt-3 text-sm font-medium text-ink">{message}</p>
      <button
        type="button"
        onClick={onRetry}
        className="mx-auto mt-4 inline-flex items-center gap-1.5 rounded-lg border border-line px-3 py-1.5 text-[13px] text-ink transition-colors hover:bg-paper focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pitch-500/40 focus-visible:ring-offset-2 focus-visible:ring-offset-surface"
      >
        <RotateCw className="h-3.5 w-3.5" aria-hidden />
        Try again
      </button>
    </div>
  );
}

export default function Dashboard({
  opportunities,
  loading,
  error,
  onRetry,
  asOf,
}: DashboardProps) {
  const count = opportunities?.length ?? 0;
  // First load shows skeletons; a re-rank keeps the current cards (dimmed) so
  // the list doesn't flash back to empty between runs.
  const firstLoad = loading && opportunities === null;
  const reRanking = loading && opportunities !== null;

  return (
    <section aria-busy={loading}>
      <div className="mb-5 flex items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl tracking-tight">Today's opportunities</h1>
          <p className="mt-1 text-[13px] text-ink-mute">
            Ranked for your teams · prices are estimates — verify on FIFA
          </p>
        </div>
        {reRanking ? (
          <span className="inline-flex shrink-0 items-center gap-1.5 text-[13px] text-ink-mute">
            <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden />
            Re-ranking…
          </span>
        ) : asOf ? (
          <span className="shrink-0 text-[13px] text-ink-mute">Latest run · {asOf}</span>
        ) : (
          !error &&
          count > 0 && <span className="shrink-0 text-[13px] text-ink-mute">{count} ranked</span>
        )}
      </div>

      <div className="mb-5 flex items-start gap-1.5 rounded-lg border border-line bg-paper px-3 py-2 text-[12px] leading-relaxed text-ink-mute">
        <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
        <span>
          Projections cover the group stage and the Round of 32. Deeper knockout
          rounds (Round of 16 onward) and best-third paths aren't projected yet.
        </span>
      </div>

      {error ? (
        <ErrorState message={error} onRetry={onRetry} />
      ) : firstLoad ? (
        <div className="space-y-4">
          <CardSkeleton />
          <CardSkeleton />
          <CardSkeleton />
        </div>
      ) : opportunities && opportunities.length === 0 ? (
        <EmptyState />
      ) : opportunities ? (
        <div
          className={`space-y-4 transition-opacity duration-200 ${reRanking ? "opacity-50" : "opacity-100"}`}
        >
          {opportunities.map((o, i) => (
            <OpportunityCard key={o.slot_id} o={o} index={i} />
          ))}
        </div>
      ) : null}
    </section>
  );
}
