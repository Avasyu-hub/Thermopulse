// Display helpers. They only FORMAT values that come from the Decision/Home JSON.
// They never calculate a new temperature, time or cost.

/** 8.51 -> "8.5"; null/undefined/NaN -> "—" */
export function fmtC(n: number | null | undefined): string {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  return n.toFixed(1);
}

/**
 * "2026-12-20T06:50:00+05:30" -> "06:50".
 * Timestamps are already IST, so we slice the string — no Date, no timezone conversion.
 */
export function hhmm(iso: string | null | undefined): string {
  if (!iso || iso.length < 16) return "—";
  return iso.slice(11, 16);
}

/** 0 -> "Free"; 150 -> "₹150"; null -> "—" */
export function inr(n: number | null | undefined): string {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  if (n === 0) return "Free";
  return `₹${n.toLocaleString("en-IN")}`;
}

/** Compact home name for the header pill: drops trailing parenthetical notes. */
export function shortHomeName(name: string | null | undefined): string {
  if (!name) return "Home";
  return name.replace(/\s*\([^)]*\)\s*$/, "").trim() || name;
}

/** "Dadi's home, Delhi (…)" -> "Delhi" (or "" when no comma). Display label only. */
export function locationHint(name: string | null | undefined): string {
  const short = shortHomeName(name);
  const idx = short.lastIndexOf(",");
  if (idx < 0) return "";
  return short.slice(idx + 1).trim();
}
