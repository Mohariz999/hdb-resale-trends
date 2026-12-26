import { ALL_TOWNS, FLAT_TYPES, slug, townFromSlug } from "./towns";

export type Measure = "price" | "perSqm";
export type Unit = "quarters" | "months";
export type Figures = { sales: number; price: number; perSqm: number };
export type Series = { at: number[]; sales: number[]; price: number[]; perSqm: number[] };
export type Periods = { labels: string[]; series: Record<string, Series> };
export type Trends = {
  snapshotDate: string;
  sales: number;
  towns: { name: string; slug: string }[];
  months: Periods;
  quarters: Periods;
  summary: Record<string, { now?: Figures; yearAgo?: Figures; y2017?: Figures }>;
};

export const MAX_LINES = 4;

/** Lines keep their slot, and so their colour, when another one is removed. */
export type Slots = (string | null)[];

export type Selection = {
  compare: "towns" | "types";
  flatType: string; // when comparing towns
  town: string; // when comparing flat types
  towns: Slots;
  types: Slots;
  measure: Measure;
  unit: Unit;
  years: number; // 0 = everything
};

export const DEFAULTS: Selection = {
  compare: "towns",
  flatType: "4 ROOM",
  town: ALL_TOWNS,
  towns: [ALL_TOWNS, "Queenstown", "Tampines"],
  types: ["3 ROOM", "4 ROOM", "5 ROOM", "EXECUTIVE"],
  measure: "price",
  unit: "quarters",
  years: 0,
};

export type Line = { slot: number; name: string; key: string };

export function lines(s: Selection): Line[] {
  const names = s.compare === "towns" ? s.towns : s.types;
  return names.flatMap((name, slot) =>
    name === null
      ? []
      : [{ slot, name, key: s.compare === "towns" ? `${name}|${s.flatType}` : `${s.town}|${name}` }],
  );
}

/** Add a name in the first free slot, or remove it. The last one cannot be removed. */
export function toggle(slots: Slots, name: string): Slots {
  const at = slots.indexOf(name);
  if (at >= 0) {
    if (slots.filter(Boolean).length === 1) return slots;
    const next = slots.map((s, i) => (i === at ? null : s));
    while (next.at(-1) === null) next.pop();
    return next;
  }
  const free = slots.indexOf(null);
  if (free >= 0) return slots.map((s, i) => (i === free ? name : s));
  return slots.length < MAX_LINES ? [...slots, name] : slots;
}

export type Point = { label: string; [line: string]: number | string | null };

/** The period the snapshot was taken in is still filling up. */
export function currentPeriod(snapshotDate: string, unit: Unit): string {
  const [year, month] = snapshotDate.split("-");
  return unit === "months" ? `${year}-${month}` : `${year}-Q${Math.ceil(Number(month) / 3)}`;
}

/**
 * One row per period. Each line has a solid part ("s0") for complete periods and a dashed part
 * ("p0") that joins the last complete period to the unfinished one.
 */
export function chartRows(data: Trends, s: Selection): { rows: Point[]; partial: string | null; thin: boolean } {
  const { labels, series } = data[s.unit];
  const perYear = s.unit === "months" ? 12 : 4;
  const from = s.years ? Math.max(0, labels.length - s.years * perYear - 1) : 0;
  const current = currentPeriod(data.snapshotDate, s.unit);
  const rows: Point[] = labels.slice(from).map((label) => ({ label }));
  let partial: string | null = null;
  let thin = false;

  for (const { slot, key } of lines(s)) {
    const entry = series[key];
    if (!entry) continue;
    let lastFull: number | null = null;
    entry.at.forEach((at, i) => {
      const row = rows[at - from];
      if (!row) return;
      const value = entry[s.measure][i];
      row[`n${slot}`] = entry.sales[i];
      if (row.label === current) {
        partial = current;
        row[`p${slot}`] = value;
        if (lastFull !== null) rows[lastFull][`p${slot}`] = rows[lastFull][`s${slot}`];
      } else {
        row[`s${slot}`] = value;
        lastFull = at - from;
        if (entry.sales[i] < 5) thin = true;
      }
    });
  }
  return { rows, partial, thin };
}

// The address bar holds the selection, so a view can be shared as a link.

const typeSlug = (type: string) => type.toLowerCase().replace(/[^a-z0-9]+/g, "-");
const typeFromSlug = (value: string) => FLAT_TYPES.find((t) => typeSlug(t) === value);

export function toQuery(s: Selection): string {
  const q = new URLSearchParams();
  const slots = (names: Slots, encode: (n: string) => string) => names.map((n) => (n ? encode(n) : "")).join(",");
  if (s.compare === "types") {
    q.set("compare", "types");
    if (s.town !== DEFAULTS.town) q.set("town", slug(s.town));
    if (slots(s.types, typeSlug) !== slots(DEFAULTS.types, typeSlug)) q.set("types", slots(s.types, typeSlug));
  } else {
    if (s.flatType !== DEFAULTS.flatType) q.set("type", typeSlug(s.flatType));
    if (slots(s.towns, slug) !== slots(DEFAULTS.towns, slug)) q.set("towns", slots(s.towns, slug));
  }
  if (s.measure !== DEFAULTS.measure) q.set("measure", "sqm");
  if (s.unit !== DEFAULTS.unit) q.set("by", "month");
  if (s.years) q.set("years", String(s.years));
  return q.toString().replaceAll("%2C", ",");
}

export function fromQuery(query: string): Selection {
  const q = new URLSearchParams(query);
  const slots = (name: string, decode: (v: string) => string | undefined, fallback: Slots): Slots => {
    const raw = q.get(name);
    if (!raw) return fallback;
    const seen = new Set<string>();
    const values = raw.split(",").slice(0, MAX_LINES).map((v) => {
      const found = decode(v);
      if (!found || seen.has(found)) return null;
      seen.add(found);
      return found;
    });
    while (values.length && values.at(-1) === null) values.pop();
    return values.length ? values : fallback;
  };
  const years = Number(q.get("years"));
  return {
    compare: q.get("compare") === "types" ? "types" : "towns",
    flatType: typeFromSlug(q.get("type") ?? "") ?? DEFAULTS.flatType,
    town: townFromSlug(q.get("town") ?? "") ?? DEFAULTS.town,
    towns: slots("towns", townFromSlug, DEFAULTS.towns),
    types: slots("types", typeFromSlug, DEFAULTS.types),
    measure: q.get("measure") === "sqm" ? "perSqm" : "price",
    unit: q.get("by") === "month" ? "months" : "quarters",
    years: [1, 3, 5].includes(years) ? years : 0,
  };
}
