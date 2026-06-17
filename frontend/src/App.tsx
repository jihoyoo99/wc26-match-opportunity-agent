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
import Dashboard from "./components/Dashboard";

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
      <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-4 sm:px-6">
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

// --- App --------------------------------------------------------------------

export default function App() {
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [loadingPrefs, setLoadingPrefs] = useState(true);
  // Starts true: the dashboard auto-runs a Preview on first load, so it shows
  // skeletons immediately rather than an empty flash.
  const [previewing, setPreviewing] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [opportunities, setOpportunities] = useState<Opportunity[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const update = useCallback((patch: Partial<FormState>) => {
    setForm((f) => ({ ...f, ...patch }));
    setSaved(false);
  }, []);

  // Run Preview for an explicit form (not via state) so callers — including the
  // first-load effect — never race a pending setForm.
  const runPreviewFor = useCallback(async (f: FormState) => {
    setPreviewing(true);
    setError(null);
    try {
      setOpportunities(await postPreview(toInput(f)));
    } catch (e) {
      setError(describeError(e));
    } finally {
      setPreviewing(false);
    }
  }, []);

  const runPreview = useCallback(() => runPreviewFor(form), [form, runPreviewFor]);

  // On first load: pull saved prefs, fill the form, then auto-Preview so the
  // dashboard is populated without the user lifting a finger.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      let initial = EMPTY_FORM;
      try {
        initial = formFromPrefs(await getPreferences());
      } catch {
        /* No saved prefs / server down: fall through with empty defaults. */
      }
      if (cancelled) return;
      setForm(initial);
      setLoadingPrefs(false);
      await runPreviewFor(initial);
    })();
    return () => {
      cancelled = true;
    };
  }, [runPreviewFor]);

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
      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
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
          <Dashboard
            opportunities={opportunities}
            loading={previewing}
            error={error}
            onRetry={runPreview}
          />
        </div>
      </main>
    </div>
  );
}
