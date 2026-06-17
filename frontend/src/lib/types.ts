// TypeScript mirrors of the backend Pydantic models (see backend/app/models.py).
// Keeping the shapes in sync here means the whole UI is type-checked against
// exactly what the API returns and accepts.

/** One team of interest involved in an opportunity, with its own odds. */
export interface OpportunityTeam {
  team: string;
  /** P(this team fills its slot); 1.0 for a confirmed group match. */
  probability: number;
}

/** A single ranked opportunity card's worth of data. */
export interface Opportunity {
  slot_id: string;
  match_label: string;
  round: string;
  venue: string;
  city: string;
  country: string;
  /** Pre-joined "City, Country" (or venue); "" if unknown. */
  location: string;
  /** ISO date string (YYYY-MM-DD) or null if not yet scheduled. */
  date: string | null;
  /** The headline (highest-probability) team. */
  projected_team: string | null;
  probability: number;
  teams: OpportunityTeam[];
  /** Face value and estimate span the seat categories (Cat 4 -> Cat 1). */
  face_value_low: number;
  face_value_high: number;
  estimated_price_low: number;
  estimated_price_high: number;
  is_estimate: boolean;
  score: number;
  reason: string;
  link: string;
}

/** The saved preferences record, exactly as GET /preferences returns it. */
export interface Preferences {
  teams: string[];
  max_price: number | null;
  /** 0.0 = rank purely on price/value; 1.0 = rank purely on matchup appeal. */
  matchup_vs_price_weight: number;
  email: string | null;
  raw_text: string | null;
}

/**
 * What the UI sends to POST /preview and PUT /preferences. Every structured
 * control is optional: omitting one (or sending null) means "not explicitly
 * set", so the value parsed from raw_text is used instead.
 */
export interface PreferencesInput {
  raw_text?: string | null;
  teams?: string[] | null;
  max_price?: number | null;
  matchup_vs_price_weight?: number | null;
  email?: string | null;
}

/** Public flags from GET /config, read at load to branch owner vs demo. */
export interface AppConfig {
  demo_mode: boolean;
}

/** GET /opportunities: the latest stored run (all null/empty if none yet). */
export interface LatestSnapshot {
  run_at: string | null;
  preferences: Preferences | null;
  opportunities: Opportunity[];
}
