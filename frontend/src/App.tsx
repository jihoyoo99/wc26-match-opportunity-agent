// App shell + state owner. App holds the single source of truth: the setup
// form values, plus the latest Preview results and their loading/error status.
// The setup sidebar edits the form and triggers Preview/Save; the dashboard
// renders whatever Preview returned. (The polished opportunity cards land in
// 7d — for now the right pane is a minimal interim list so the wiring is
// observable and testable.)

import { useCallback, useEffect, useState } from "react";
import { Bell } from "lucide-react";

import { ApiError, getPreferences, postPreview, putPreferences } from "./lib/api";
import type { Opportunity, Preferences, PreferencesInput } from "./lib/types";
import SetupPanel, { type FormState } from "./components/SetupPanel";

const EMPTY_FORM: FormState = {
  raw_text: "",
  teams: [],
  max_price: "",
  matchup_vs_price_weight: 0.5,
  email: "",
};

function formFromPrefs(p: Preferences): FormState {
  return {
    raw_text: p.raw_text ?? "",
    teams: p.teams,
    max_price: p.max_price == null ? "" : String(p.max_price),
    matchup_vs_price_weight: p.matchup_vs_price_weight,
    email: p.email ?? "",
  };
}

function toInput(form: FormState): PreferencesInput {
  return {
    raw_text: form.raw_text.trim() || null,
    // Empty chips => null, so the plain-language text (or the default-nations
    // fallback) drives team selection. Non-empty chips are an explicit override.
    teams: form.teams.length > 0 ? form.teams : null,
    max_price: form.max_price.trim() === "" ? null : Number(form.max_price),
    matchup_vs_price_weight: form.matchup_vs_price_weight,
    email: form.email.trim() || null,
  };
}

function describeError(e: unknown): string {
  if (e instanceof ApiError) {
    return e.status === 0
      ? "Can't reach the server — is the backend running?"
      : `The server returned an error (${e.status}).`;
  }
  return "Something went wrong.";
}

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

// --- Interim dashboard (replaced by the real cards in 7d) -------------------

function InterimDashboard({
  opportunities,
  previewing,
  error,
}: {
  opportunities: Opportunity[] | null;
  previewing: boolean;
  error: string | null;
}) {
  return (
    <section>
      <div className="mb-5">
        <h1 className="font-display text-2xl tracking-tight">Today's opportunities</h1>
        <p className="mt-1 text-[13px] text-ink-mute">
          Ranked for your teams · prices are estimates — verify on FIFA
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-line bg-surface p-5 text-sm text-ink-soft">
          {error}
        </div>
      )}

      {!error && previewing && (
        <p className="text-sm text-ink-mute">Re-ranking…</p>
      )}

      {!error && !previewing && opportunities === null && (
        <p className="text-sm text-ink-mute">Hit Preview to see opportunities.</p>
      )}

      {!error && !previewing && opportunities !== null && (
        <ol className="space-y-2">
          {opportunities.map((o, i) => (
            <li
              key={o.slot_id}
              className="flex items-center gap-3 rounded-xl border border-line bg-surface px-4 py-3 text-sm"
            >
              <span className="tabular w-6 text-ink-mute">{i + 1}</span>
              <span className="flex-1">{o.match_label}</span>
              <span className="text-ink-mute">{o.round}</span>
              <span className="tabular font-medium text-pitch-700">{Math.round(o.score)}</span>
            </li>
          ))}
          {opportunities.length === 0 && (
            <li className="rounded-xl border border-line bg-surface px-4 py-3 text-sm text-ink-mute">
              No opportunities matched these preferences.
            </li>
          )}
        </ol>
      )}
    </section>
  );
}

// --- App --------------------------------------------------------------------

export default function App() {
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [loadingPrefs, setLoadingPrefs] = useState(true);
  const [previewing, setPreviewing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [opportunities, setOpportunities] = useState<Opportunity[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const update = useCallback((patch: Partial<FormState>) => {
    setForm((f) => ({ ...f, ...patch }));
    setSaved(false);
  }, []);

  useEffect(() => {
    getPreferences()
      .then((p) => setForm(formFromPrefs(p)))
      .catch(() => {
        /* No saved prefs / server down: keep the empty defaults. */
      })
      .finally(() => setLoadingPrefs(false));
  }, []);

  const runPreview = useCallback(async () => {
    setPreviewing(true);
    setError(null);
    try {
      setOpportunities(await postPreview(toInput(form)));
    } catch (e) {
      setError(describeError(e));
    } finally {
      setPreviewing(false);
    }
  }, [form]);

  const save = useCallback(async () => {
    setSaving(true);
    setError(null);
    try {
      const result = await putPreferences(toInput(form));
      setForm(formFromPrefs(result));
      setSaved(true);
    } catch (e) {
      setError(describeError(e));
    } finally {
      setSaving(false);
    }
  }, [form]);

  return (
    <div className="min-h-screen bg-paper text-ink">
      <TopBar />
      <main className="mx-auto max-w-6xl px-6 py-8">
        <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-[320px_minmax(0,1fr)]">
          <SetupPanel
            form={form}
            onChange={update}
            onPreview={runPreview}
            onSave={save}
            previewing={previewing}
            saving={saving}
            saved={saved}
            loadingPrefs={loadingPrefs}
          />
          <InterimDashboard
            opportunities={opportunities}
            previewing={previewing}
            error={error}
          />
        </div>
      </main>
    </div>
  );
}
