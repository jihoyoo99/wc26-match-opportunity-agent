// The setup sidebar: a plain-language box, team chips, max price, the
// value-vs-matchup slider, email, and the Preview / Save actions. It is a
// "controlled" component — App owns the form values and passes them in, and
// every edit calls onChange so App always holds the single source of truth.

import { useState } from "react";
import { Check, Loader2, Lock, Play, Plus, Save, X } from "lucide-react";

/** The editable form values. max_price is a string so the input can be empty. */
export interface FormState {
  raw_text: string;
  teams: string[];
  max_price: string;
  matchup_vs_price_weight: number;
  email: string;
}

interface SetupPanelProps {
  form: FormState;
  onChange: (patch: Partial<FormState>) => void;
  onPreview: () => void;
  onSave: () => void;
  previewing: boolean;
  saving: boolean;
  saved: boolean;
  loadingPrefs: boolean;
  /** Read-only demo: inputs disabled, no Preview/Save (set by DEMO_MODE). */
  readOnly?: boolean;
}

const fieldClass =
  "w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm text-ink " +
  "placeholder:text-ink-mute focus:border-pitch-500 focus:outline-none " +
  "focus:ring-2 focus:ring-pitch-500/20 transition-colors " +
  "disabled:cursor-not-allowed disabled:bg-paper disabled:text-ink-soft";

const labelClass = "mb-1.5 block text-[13px] font-medium text-ink";

const focusRing =
  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pitch-500/40 " +
  "focus-visible:ring-offset-2 focus-visible:ring-offset-surface";

function weightLabel(weight: number): string {
  if (weight <= 0.34) return "Prioritising value";
  if (weight >= 0.66) return "Prioritising matchups";
  return "Balanced";
}

function PanelSkeleton() {
  return (
    <div className="mt-5 space-y-4">
      <div className="h-20 w-full animate-pulse rounded-lg bg-line/70" />
      <div className="h-3.5 w-14 animate-pulse rounded bg-line/70" />
      <div className="flex gap-2">
        <div className="h-7 w-16 animate-pulse rounded-md bg-line/70" />
        <div className="h-7 w-20 animate-pulse rounded-md bg-line/70" />
      </div>
      <div className="h-9 w-full animate-pulse rounded-lg bg-line/70" />
      <div className="h-9 w-full animate-pulse rounded-lg bg-line/70" />
    </div>
  );
}

export default function SetupPanel({
  form,
  onChange,
  onPreview,
  onSave,
  previewing,
  saving,
  saved,
  loadingPrefs,
  readOnly = false,
}: SetupPanelProps) {
  const [draftTeam, setDraftTeam] = useState("");

  function addTeam() {
    const name = draftTeam.trim();
    if (!name) return;
    const exists = form.teams.some((t) => t.toLowerCase() === name.toLowerCase());
    if (!exists) onChange({ teams: [...form.teams, name] });
    setDraftTeam("");
  }

  function removeTeam(name: string) {
    onChange({ teams: form.teams.filter((t) => t !== name) });
  }

  const weightPct = Math.round(form.matchup_vs_price_weight * 100);

  return (
    <aside className="lg:sticky lg:top-20">
      <div className="rounded-2xl border border-line bg-surface p-5">
        <div className="flex items-center justify-between gap-2">
          <h2 className="font-display text-lg">Set up your agent</h2>
          {readOnly && (
            <span className="inline-flex items-center gap-1 rounded-md border border-line bg-paper px-2 py-0.5 text-[11px] text-ink-mute">
              <Lock className="h-3 w-3" aria-hidden /> Demo
            </span>
          )}
        </div>
        <p className="mt-1 text-[13px] text-ink-mute">
          {readOnly
            ? "A read-only demo, showing the latest daily run."
            : "Describe it in plain English, or use the controls."}
        </p>

        {loadingPrefs ? (
          <PanelSkeleton />
        ) : (
          <div className="mt-5">
            <label className={labelClass} htmlFor="raw_text">
              In your words
            </label>
            <textarea
              id="raw_text"
              rows={4}
              disabled={readOnly}
              className={`${fieldClass} resize-none leading-relaxed`}
              placeholder="e.g. Follow Brazil and Mexico. Budget about $400 a ticket. I care more about big matchups than price."
              value={form.raw_text}
              onChange={(e) => onChange({ raw_text: e.target.value })}
            />

            <div className="mt-4">
              <span className={labelClass}>Teams</span>
              {form.teams.length > 0 && (
                <div className="mb-2 flex flex-wrap gap-2">
                  {form.teams.map((team) => (
                    <span
                      key={team}
                      className="inline-flex items-center gap-1.5 rounded-md border border-pitch-100 bg-pitch-50 px-2.5 py-1 text-[13px] text-pitch-800"
                    >
                      {team}
                      {!readOnly && (
                        <button
                          type="button"
                          aria-label={`Remove ${team}`}
                          className={`rounded text-pitch-600 hover:text-pitch-800 ${focusRing}`}
                          onClick={() => removeTeam(team)}
                        >
                          <X className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </span>
                  ))}
                </div>
              )}
              {!readOnly && (
                <div className="flex gap-2">
                  <input
                    className={fieldClass}
                    placeholder="Add a team and press Enter"
                    value={draftTeam}
                    onChange={(e) => setDraftTeam(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === ",") {
                        e.preventDefault();
                        addTeam();
                      }
                    }}
                  />
                  <button
                    type="button"
                    aria-label="Add team"
                    onClick={addTeam}
                    className={`flex shrink-0 items-center justify-center rounded-lg border border-line px-3 text-ink-soft hover:bg-paper ${focusRing}`}
                  >
                    <Plus className="h-4 w-4" />
                  </button>
                </div>
              )}
            </div>

            <div className="mt-4">
              <label className={labelClass} htmlFor="max_price">
                Max price per ticket
              </label>
              <div className="relative">
                <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-sm text-ink-mute">
                  $
                </span>
                <input
                  id="max_price"
                  inputMode="numeric"
                  disabled={readOnly}
                  className={`${fieldClass} pl-7 tabular`}
                  placeholder="No limit"
                  value={form.max_price}
                  onChange={(e) => {
                    const cleaned = e.target.value.replace(/[^\d]/g, "");
                    onChange({ max_price: cleaned });
                  }}
                />
              </div>
            </div>

            <div className="mt-4">
              <div className="mb-1.5 flex items-baseline justify-between">
                <span className="text-[13px] font-medium text-ink">
                  Value vs. matchup
                </span>
                <span className="text-[12px] text-pitch-700">
                  {weightLabel(form.matchup_vs_price_weight)}
                </span>
              </div>
              <input
                type="range"
                min={0}
                max={100}
                step={1}
                value={weightPct}
                disabled={readOnly}
                aria-label="Value versus matchup preference"
                className="w-full accent-pitch-600 disabled:cursor-not-allowed disabled:opacity-60"
                onChange={(e) =>
                  onChange({ matchup_vs_price_weight: Number(e.target.value) / 100 })
                }
              />
              <div className="mt-1 flex justify-between text-[11px] text-ink-mute">
                <span>Best value</span>
                <span>Best matchup</span>
              </div>
            </div>

            <div className="mt-4">
              <label className={labelClass} htmlFor="email">
                Email for daily digest
              </label>
              <input
                id="email"
                type="email"
                disabled={readOnly}
                className={fieldClass}
                placeholder="you@example.com"
                value={form.email}
                onChange={(e) => onChange({ email: e.target.value })}
              />
            </div>

            {readOnly ? (
              <p className="mt-5 text-[12px] leading-relaxed text-ink-mute">
                These are the preferences behind the run shown on the right. Run
                your own instance to edit them and preview live.
              </p>
            ) : (
              <>
                <div className="mt-5 space-y-2">
                  <button
                    type="button"
                    onClick={onPreview}
                    disabled={previewing}
                    className={`flex w-full items-center justify-center gap-2 rounded-lg bg-pitch-700 px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-pitch-800 disabled:opacity-60 ${focusRing}`}
                  >
                    {previewing ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Play className="h-4 w-4" />
                    )}
                    {previewing ? "Re-ranking…" : "Preview"}
                  </button>
                  <button
                    type="button"
                    onClick={onSave}
                    disabled={saving}
                    className={`flex w-full items-center justify-center gap-2 rounded-lg border border-line px-4 py-2.5 text-sm text-ink transition-colors hover:bg-paper disabled:opacity-60 ${focusRing}`}
                  >
                    {saving ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : saved ? (
                      <Check className="h-4 w-4 text-pitch-700" />
                    ) : (
                      <Save className="h-4 w-4" />
                    )}
                    {saved ? "Saved" : "Save preferences"}
                  </button>
                </div>

                <p className="mt-3 text-[11px] leading-relaxed text-ink-mute">
                  Leave it all blank and I'll default to FIFA's top-ranked nations.
                </p>
              </>
            )}
          </div>
        )}
      </div>
    </aside>
  );
}
