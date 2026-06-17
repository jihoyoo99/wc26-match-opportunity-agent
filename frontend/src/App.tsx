// App shell: a sticky top bar over a two-pane layout — the setup sidebar on the
// left, the ranked dashboard on the right (stacking to one column on small
// screens). The panes hold structured placeholders for now; the real setup
// panel (7c) and opportunity cards (7d) drop into these same slots next.

import { Bell } from "lucide-react";

function TopBar() {
  return (
    <header className="sticky top-0 z-20 border-b border-line bg-paper/85 backdrop-blur-sm">
      <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-6">
        <div className="flex items-center gap-2.5">
          <span className="h-2.5 w-2.5 rounded-full bg-pitch-500" aria-hidden />
          <span className="font-display text-[15px] tracking-tight">
            World Cup 2026
            <span className="ml-1.5 font-sans text-[13px] text-ink-mute">
              · Match Opportunity Agent
            </span>
          </span>
        </div>
        <div className="flex items-center gap-1.5 text-[13px] text-ink-soft">
          <Bell className="h-4 w-4" aria-hidden />
          <span className="hidden sm:inline">Daily digest · on</span>
        </div>
      </div>
    </header>
  );
}

function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`animate-pulse rounded-md bg-line/70 ${className}`} />;
}

function SetupPlaceholder() {
  return (
    <aside className="lg:sticky lg:top-20">
      <div className="rounded-2xl border border-line bg-surface p-5">
        <h2 className="font-display text-lg">Set up your agent</h2>
        <p className="mt-1 text-[13px] text-ink-mute">
          Describe it in plain English, or use the controls.
        </p>
        <div className="mt-5 space-y-4">
          <Skeleton className="h-20 w-full" />
          <Skeleton className="h-3.5 w-14" />
          <div className="flex flex-wrap gap-2">
            <Skeleton className="h-7 w-16" />
            <Skeleton className="h-7 w-20" />
            <Skeleton className="h-7 w-24" />
          </div>
          <Skeleton className="h-9 w-full" />
          <Skeleton className="h-9 w-full" />
          <div className="pt-1">
            <Skeleton className="h-9 w-full rounded-lg" />
            <div className="mt-2">
              <Skeleton className="h-9 w-full rounded-lg" />
            </div>
          </div>
        </div>
      </div>
    </aside>
  );
}

function CardPlaceholder() {
  return (
    <div className="rounded-2xl border border-line bg-surface p-5">
      <div className="flex items-start justify-between">
        <div className="space-y-2.5">
          <Skeleton className="h-5 w-24 rounded-full" />
          <Skeleton className="h-5 w-56" />
        </div>
        <Skeleton className="h-11 w-11 rounded-full" />
      </div>
      <div className="mt-4 flex gap-4">
        <Skeleton className="h-3.5 w-44" />
        <Skeleton className="h-3.5 w-24" />
      </div>
      <Skeleton className="mt-4 h-1.5 w-full rounded-full" />
      <Skeleton className="mt-4 h-3.5 w-full" />
      <Skeleton className="mt-2 h-3.5 w-2/3" />
    </div>
  );
}

function DashboardPlaceholder() {
  return (
    <section>
      <div className="mb-5">
        <h1 className="font-display text-2xl tracking-tight">Today's opportunities</h1>
        <p className="mt-1 text-[13px] text-ink-mute">
          Ranked for your teams · prices are estimates — verify on FIFA
        </p>
      </div>
      <div className="space-y-4">
        <CardPlaceholder />
        <CardPlaceholder />
      </div>
    </section>
  );
}

export default function App() {
  return (
    <div className="min-h-screen bg-paper text-ink">
      <TopBar />
      <main className="mx-auto max-w-6xl px-6 py-8">
        <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-[320px_minmax(0,1fr)]">
          <SetupPlaceholder />
          <DashboardPlaceholder />
        </div>
      </main>
    </div>
  );
}
