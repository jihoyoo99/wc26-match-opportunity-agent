// Small, pure display formatters. Kept here (not in components) so they're easy
// to reason about and reuse. All money is whole-dollar; all dates avoid the
// Date() timezone trap by parsing the ISO parts by hand.

const MONTHS = [
  "Jan", "Feb", "Mar", "Apr", "May", "Jun",
  "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
];

/** "2026-06-22" -> "Jun 22, 2026". Empty/invalid input -> "". */
export function formatDate(iso: string | null): string {
  if (!iso) return "";
  const [y, m, d] = iso.split("-").map(Number);
  if (!y || !m || !d || m < 1 || m > 12) return "";
  return `${MONTHS[m - 1]} ${d}, ${y}`;
}

/** 1446.67 -> "$1,447". */
export function formatMoney(n: number): string {
  return "$" + Math.round(n).toLocaleString("en-US");
}

/** A low–high span, collapsed to a single value when the ends are equal. */
export function formatMoneyRange(low: number, high: number): string {
  if (Math.round(low) === Math.round(high)) return formatMoney(low);
  return `${formatMoney(low)}–${formatMoney(high)}`;
}

/** The stadium + "City, Country" line, with empty parts dropped. */
export function formatPlace(venue: string, location: string): string {
  return [venue, location].filter(Boolean).join(" · ");
}
