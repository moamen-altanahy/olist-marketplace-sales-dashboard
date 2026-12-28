/** Number and text formatting shared by the panels. Kept free of the DOM so it can be unit tested. */

export type Fmt = "" | "money" | "pct" | "num";

export function fmt(value: unknown, kind: Fmt): string {
  if (value === null || value === undefined) return "-";
  if (kind === "money") {
    return Number(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  if (kind === "pct") return (Number(value) * 100).toFixed(1) + "%";
  if (kind === "num") return Number(value).toLocaleString("en-US");
  return String(value);
}

/** Whole reais, as the notes panel prints them. */
export function money(value: unknown): string {
  return "R$" + Number(value).toLocaleString("en-US", { maximumFractionDigits: 0 });
}

const ESCAPES: Record<string, string> = { "&": "&amp;", "<": "&lt;", ">": "&gt;" };

export function esc(value: unknown): string {
  return String(value).replace(/[&<>]/g, (c) => ESCAPES[c] ?? c);
}

/** The element with this id, or a thrown error naming it: a missing element is a bug, not a silent no-op. */
export function byId<T extends HTMLElement>(id: string): T {
  const el = document.getElementById(id);
  if (!el) throw new Error(`the page has no #${id}`);
  return el as T;
}
