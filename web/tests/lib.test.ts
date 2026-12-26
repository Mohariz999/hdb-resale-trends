import { describe, expect, it } from "vitest";
import { change, lease, period, shortDollars } from "../src/lib/format";
import { addressMatcher, median, unpack } from "../src/lib/sales";
import { TOWNS, flatTypeLabel, slug, townFromSlug } from "../src/lib/towns";
import { DEFAULTS, type Trends, chartRows, currentPeriod, fromQuery, lines, toQuery, toggle } from "../src/lib/trends";

describe("shared links", () => {
  it("default view has a clean address", () => expect(toQuery(DEFAULTS)).toBe(""));

  it("round-trips every setting, including empty slots", () => {
    const s = {
      ...DEFAULTS,
      flatType: "EXECUTIVE",
      towns: ["Bedok", null, "Kallang/Whampoa"],
      measure: "perSqm" as const,
      unit: "months" as const,
      years: 5,
    };
    expect(fromQuery(toQuery(s))).toEqual(s);
    const t = { ...DEFAULTS, compare: "types" as const, town: "Bishan", types: ["5 ROOM"] };
    expect(fromQuery(toQuery(t))).toEqual(t);
  });

  it("ignores nonsense and repeats", () => {
    expect(fromQuery("towns=atlantis&type=9-room&years=99&by=week")).toEqual(DEFAULTS);
    expect(fromQuery("towns=bedok,bedok").towns).toEqual(["Bedok"]);
  });
});

describe("lines", () => {
  it("keep their colour slot when another is removed, and new ones fill the gap", () => {
    const without = toggle(["A", "B", "C"], "B");
    expect(without).toEqual(["A", null, "C"]);
    expect(toggle(without, "D")).toEqual(["A", "D", "C"]);
  });
  it("never drop below one or above four", () => {
    expect(toggle(["A"], "A")).toEqual(["A"]);
    expect(toggle(["A", "B", "C", "D"], "E")).toEqual(["A", "B", "C", "D"]);
  });
});

describe("chart rows", () => {
  const series = { at: [0, 1, 2], sales: [9, 9, 2], price: [100, 110, 90], perSqm: [1, 2, 3] };
  const periods = { labels: ["2026-Q2", "2026-Q3", "2026-Q4"], series: { "Singapore|4 ROOM": series } };
  const data = { snapshotDate: "2026-12-26", months: periods, quarters: periods, summary: {} } as unknown as Trends;

  it("keep the unfinished period apart and join it to the last complete one", () => {
    const { rows, partial, thin } = chartRows(data, { ...DEFAULTS, towns: ["Singapore"] });
    expect(partial).toBe("2026-Q4");
    expect(rows[2]).toEqual({ label: "2026-Q4", p0: 90, n0: 2 });
    expect(rows[1]).toEqual({ label: "2026-Q3", s0: 110, p0: 110, n0: 9 });
    expect(thin).toBe(false);
  });
  it("treat every period as complete once the next one has started", () => {
    const { partial, rows } = chartRows({ ...data, snapshotDate: "2027-01-02" }, { ...DEFAULTS, towns: ["Singapore"] });
    expect(partial).toBeNull();
    expect(rows[2].s0).toBe(90);
  });
  it("find the current period", () => {
    expect(currentPeriod("2026-04-01", "quarters")).toBe("2026-Q2");
    expect(currentPeriod("2026-04-01", "months")).toBe("2026-04");
  });
  it("build keys the way the pipeline names them", () =>
    expect(lines({ ...DEFAULTS, compare: "types", town: "Bedok", types: ["3 ROOM"] })[0].key).toBe("Bedok|3 ROOM"));
});

describe("address search", () => {
  const at = (query: string, block: string, street: string) => addressMatcher(query)({ block, street });
  it("accepts long and short street names", () => {
    expect(at("bukit batok street 21", "210", "Bt Batok St 21")).toBe(true);
    expect(at("Blk 88 commonwealth drive", "88", "C'wealth Dr")).toBe(true);
    expect(at("210 bt batok", "210", "Bt Batok St 21")).toBe(true);
  });
  it("matches block numbers in full unless still being typed", () => {
    expect(at("21 bedok", "210", "Bedok Nth Ave 1")).toBe(false);
    expect(at("21", "210", "Bedok Nth Ave 1")).toBe(true);
  });
  it("matches everything when empty", () => expect(at(" ", "1", "Any Rd")).toBe(true));
});

it("unpacks columns into sales", () => {
  const file = { town: "X", count: 2, text: { street: ["A", "B"] }, columns: { street: [1, 0], price: [5, 6] } };
  expect(unpack(file)).toEqual([
    { id: 0, street: "B", price: 5 },
    { id: 1, street: "A", price: 6 },
  ]);
});

it("formats", () => {
  expect(shortDollars(612000)).toBe("$612k");
  expect(shortDollars(1250000)).toBe("$1.25m");
  expect(period("2026-Q4")).toBe("Q4 2026");
  expect(period("2026-12")).toBe("Dec 2026");
  expect(lease(736)).toBe("61 yr 4 mo");
  expect(change(100, 104.25)).toBe("+4.3%");
  expect(change(100, 80)).toBe("\u221220%");
  expect(change(undefined, 80)).toBeNull();
  expect(median([3, 1, 2, 10])).toBe(2.5);
  expect(flatTypeLabel("MULTI-GENERATION")).toBe("Multi-generation");
  expect(TOWNS.every((t) => townFromSlug(slug(t)) === t)).toBe(true);
});
