const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export const number = (n: number) => n.toLocaleString("en-SG");
export const dollars = (n: number) => `$${Math.round(n).toLocaleString("en-SG")}`;

/** 612000 -> "$612k", 1250000 -> "$1.25m" */
export function shortDollars(n: number): string {
  if (n >= 1_000_000) return `$${Number((n / 1_000_000).toFixed(2))}m`;
  if (n >= 10_000) return `$${Math.round(n / 1000)}k`;
  return dollars(n);
}

/** "2026-12" -> "Dec 2026", "2026-Q4" -> "Q4 2026" */
export function period(label: string): string {
  const [year, part] = label.split("-");
  return part.startsWith("Q") ? `${part} ${year}` : `${MONTHS[Number(part) - 1]} ${year}`;
}

/** "2026-12-26" -> "26 Dec 2026" */
export function day(iso: string): string {
  const [year, month, date] = iso.split("-");
  return `${Number(date)} ${MONTHS[Number(month) - 1]} ${year}`;
}

export function lease(months: number): string {
  const years = Math.floor(months / 12);
  const rest = months % 12;
  return rest ? `${years} yr ${rest} mo` : `${years} yr`;
}

/** Change from one value to another as "+4.2%", or null when there is nothing to compare. */
export function change(from: number | undefined, to: number | undefined): string | null {
  if (!from || to === undefined) return null;
  const percent = ((to - from) / from) * 100;
  const text = Math.abs(percent) >= 10 ? percent.toFixed(0) : percent.toFixed(1);
  if (Number(text) === 0) return "0%";
  return `${percent > 0 ? "+" : "\u2212"}${text.replace("-", "")}%`;
}
