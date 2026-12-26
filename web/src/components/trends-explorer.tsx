"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { change, day, dollars, number, period } from "@/lib/format";
import { ALL_TOWNS, FLAT_TYPES, TOWNS, flatTypeLabel, slug } from "@/lib/towns";
import {
  DEFAULTS,
  MAX_LINES,
  type Selection,
  type Trends,
  chartRows,
  fromQuery,
  lines,
  toQuery,
  toggle,
} from "@/lib/trends";
import { useJson } from "@/lib/use-json";
import { LoadFailed, Segmented, Select } from "./controls";
import { TrendChart, colour } from "./trend-chart";

const place = (town: string) => (town === ALL_TOWNS ? "all of Singapore" : town);
const townLabel = (town: string) => (town === ALL_TOWNS ? "All of Singapore" : town);

export function TrendsExplorer() {
  const { data, failed, retry } = useJson<Trends>("/data/trends.json");
  const [selection, setSelection] = useState<Selection>(DEFAULTS);

  // The page is pre-built, so the shared link in the address bar is only known in the browser.
  useEffect(() => {
    const read = () => setSelection(fromQuery(window.location.search));
    read();
    window.addEventListener("popstate", read);
    return () => window.removeEventListener("popstate", read);
  }, []);

  const update = (patch: Partial<Selection>) => {
    const next = { ...selection, ...patch };
    setSelection(next);
    const query = toQuery(next);
    window.history.replaceState(null, "", query ? `?${query}` : window.location.pathname);
  };

  return (
    <>
      <section className="wrap pt-8" aria-label="Choose what to compare">
        <Controls selection={selection} update={update} />
      </section>
      {failed && (
        <div className="wrap pt-8">
          <LoadFailed retry={retry} />
        </div>
      )}
      {!failed && !data && (
        <div className="wrap pt-8" role="status">
          <div className="flex h-105 items-center justify-center rounded-lg bg-wash text-muted">Loading prices</div>
        </div>
      )}
      {data && <Results data={data} selection={selection} update={update} />}
    </>
  );
}

type Update = (patch: Partial<Selection>) => void;

function Controls({ selection: s, update }: { selection: Selection; update: Update }) {
  const byTown = s.compare === "towns";
  const slots = byTown ? s.towns : s.types;
  const chosen = lines(s);
  const full = chosen.length >= MAX_LINES;
  const choices = (byTown ? [ALL_TOWNS, ...TOWNS] : FLAT_TYPES).filter((n) => !slots.includes(n));
  const label = byTown ? townLabel : flatTypeLabel;
  const change = (name: string) => update(byTown ? { towns: toggle(slots, name) } : { types: toggle(slots, name) });

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-4 sm:flex sm:flex-wrap sm:items-end">
        <Segmented
          wide
          label="Compare"
          value={s.compare}
          onChange={(compare) => update({ compare })}
          options={[
            { value: "towns", label: "Towns" },
            { value: "types", label: "Flat types" },
          ]}
        />
        {byTown ? (
          <Select
            wide
            id="flat-type"
            label="Flat type"
            value={s.flatType}
            onChange={(flatType) => update({ flatType })}
            options={FLAT_TYPES.map((t) => ({ value: t, label: flatTypeLabel(t) }))}
          />
        ) : (
          <Select
            wide
            id="town"
            label="Town"
            value={s.town}
            onChange={(town) => update({ town })}
            options={[ALL_TOWNS, ...TOWNS].map((t) => ({ value: t, label: townLabel(t) }))}
          />
        )}
        <Segmented
          label="Show"
          value={s.measure}
          onChange={(measure) => update({ measure })}
          options={[
            { value: "price", label: "Price" },
            { value: "perSqm", label: "Per sqm" },
          ]}
        />
        <Segmented
          label="Group by"
          value={s.unit}
          onChange={(unit) => update({ unit })}
          options={[
            { value: "quarters", label: "Quarter" },
            { value: "months", label: "Month" },
          ]}
        />
        <Segmented
          wide
          label="Period"
          value={s.years}
          onChange={(years) => update({ years })}
          options={[
            { value: 1, label: "1 yr" },
            { value: 3, label: "3 yr" },
            { value: 5, label: "5 yr" },
            { value: 0, label: "All" },
          ]}
        />
      </div>
      <ul className="flex flex-wrap items-center gap-2" aria-label="Lines on the chart">
        {chosen.map(({ slot, name }) => (
          <li key={slot} className="flex h-11 items-center gap-2 rounded-lg border border-line pl-3">
            <span className="h-1 w-5 rounded-full" style={{ background: colour(slot) }} />
            {label(name)}
            <button
              type="button"
              disabled={chosen.length === 1}
              onClick={() => change(name)}
              aria-label={`Remove ${label(name)}`}
              className="h-full w-10 cursor-pointer rounded-r-lg text-xl leading-none text-muted hover:bg-wash hover:text-ink disabled:invisible"
            >
              ×
            </button>
          </li>
        ))}
        <li>
          <label htmlFor="add-line" className="sr-only">
            {byTown ? "Add a town" : "Add a flat type"}
          </label>
          <select
            id="add-line"
            className="field cursor-pointer disabled:cursor-default disabled:text-muted"
            value=""
            disabled={full || !choices.length}
            onChange={(e) => change(e.target.value)}
          >
            <option value="">{full ? `Up to ${MAX_LINES} at once` : byTown ? "Add a town" : "Add a flat type"}</option>
            {choices.map((c) => (
              <option key={c} value={c}>
                {label(c)}
              </option>
            ))}
          </select>
        </li>
      </ul>
    </div>
  );
}

function Results({ data, selection: s, update }: { data: Trends; selection: Selection; update: Update }) {
  const chosen = lines(s);
  const byTown = s.compare === "towns";
  const label = byTown ? townLabel : flatTypeLabel;
  const { rows, partial, thin } = chartRows(data, s);
  const empty = chosen.filter(({ key }) => !data[s.unit].series[key]);
  const subject = byTown ? `${flatTypeLabel(s.flatType)} flats` : `Flats in ${place(s.town)}`;

  return (
    <>
      <section className="wrap pt-8">
        <h2 className="text-xl font-bold">
          {subject}: median resale price{s.measure === "perSqm" && " per sqm"}
        </h2>
        <p className="mt-1 mb-4 text-muted">
          {partial && `The dashed end is ${period(partial)} so far, up to ${day(data.snapshotDate)}. `}
          {thin && "Some periods have fewer than 5 sales, so the line can jump."}
        </p>
        {empty.length === chosen.length ? (
          <p className="flex h-60 items-center justify-center rounded-lg bg-wash text-muted">
            No resales of this kind since 2017. Try another flat type or town.
          </p>
        ) : (
          <TrendChart rows={rows} series={chosen} partial={partial} measure={s.measure} labelOf={label} />
        )}
      </section>

      <section className="wrap pt-10">
        <h2 className="text-xl font-bold">The past 12 months</h2>
        <p className="mt-1 mb-4 text-muted">Complete months only, compared with the 12 months before and with 2017.</p>
        <div className="overflow-x-auto">
          <table className="w-full text-left max-sm:text-sm">
            <thead className="border-b border-line text-sm text-muted">
              <tr>
                <th className="py-2 pr-3 sm:pr-4 font-normal">{byTown ? "Town" : "Flat type"}</th>
                <th className="py-2 pr-3 sm:pr-4 text-right font-normal">
                  Median{s.measure === "perSqm" && " per sqm"}
                </th>
                <th className="py-2 pr-3 sm:pr-4 text-right font-normal">1 year</th>
                <th className="py-2 pr-3 sm:pr-4 text-right font-normal">Since 2017</th>
                <th className="py-2 text-right font-normal">Sales</th>
              </tr>
            </thead>
            <tbody>
              {chosen.map(({ slot, name, key }) => {
                const f = data.summary[key];
                const now = f?.now?.[s.measure];
                return (
                  <tr key={slot} className="border-b border-line">
                    <th scope="row" className="py-3 pr-3 sm:pr-4 font-normal">
                      <span
                        className="mr-2 inline-block h-1 w-4 rounded-full align-middle"
                        style={{ background: colour(slot) }}
                      />
                      {label(name)}
                    </th>
                    <td className="py-3 pr-3 sm:pr-4 text-right font-semibold">{now ? dollars(now) : "None sold"}</td>
                    <td className="py-3 pr-3 sm:pr-4 text-right">{change(f?.yearAgo?.[s.measure], now) ?? "n/a"}</td>
                    <td className="py-3 pr-3 sm:pr-4 text-right">{change(f?.y2017?.[s.measure], now) ?? "n/a"}</td>
                    <td className="py-3 text-right">{number(f?.now?.sales ?? 0)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {byTown && <Ranking data={data} selection={s} update={update} />}
    </>
  );
}

function Ranking({ data, selection: s, update }: { data: Trends; selection: Selection; update: Update }) {
  const ranked = TOWNS.flatMap((town) => {
    const now = data.summary[`${town}|${s.flatType}`]?.now;
    return now ? [{ town, value: now[s.measure], sales: now.sales }] : [];
  }).sort((a, b) => b.value - a.value);
  if (!ranked.length) return null;
  const max = ranked[0].value;
  const missing = TOWNS.length - ranked.length;
  const full = lines(s).length >= MAX_LINES;

  return (
    <section className="wrap pt-12">
      <h2 className="text-xl font-bold">
        {flatTypeLabel(s.flatType)} flats, from the most expensive town to the cheapest
      </h2>
      <p className="mt-1 mb-4 max-w-2xl text-muted">
        Median {s.measure === "perSqm" ? "price per sqm" : "price"} over the past 12 complete months. Choose a town to
        see its past sales.
        {missing > 0 && ` ${missing} ${missing === 1 ? "town" : "towns"} had none.`}
      </p>
      <div className="grid gap-x-10 lg:grid-cols-2">
        {[ranked.slice(0, Math.ceil(ranked.length / 2)), ranked.slice(Math.ceil(ranked.length / 2))].map((half, i) => (
          <ol key={i}>
              {half.map(({ town, value, sales }) => {
                const on = s.towns.includes(town);
                return (
                  <li key={town} className="flex items-center gap-3 border-b border-line py-1.5">
                    <Link href={`/sales/${slug(town)}/`} className="w-34 shrink-0 py-2 hover:underline sm:w-40">
                      {town}
                    </Link>
                    <span className="h-4 flex-1">
                      <span
                        className="block h-full rounded-r bg-bar"
                        style={{ width: `${(value / max) * 100}%` }}
                      />
                    </span>
                    <span className="w-24 text-right">
                      <span className="block font-semibold">{dollars(value)}</span>
                      <span className="block text-sm text-muted">
                        {number(sales)} {sales === 1 ? "sale" : "sales"}
                      </span>
                    </span>
                    <button
                      type="button"
                      aria-pressed={on}
                      disabled={!on && full}
                      onClick={() => update({ towns: toggle(s.towns, town) })}
                      aria-label={`${on ? "Remove" : "Add"} ${town} ${on ? "from" : "to"} the chart`}
                      className="h-10 w-10 cursor-pointer rounded-lg border border-line text-lg leading-none hover:bg-wash disabled:cursor-default disabled:opacity-35 aria-pressed:bg-ink aria-pressed:text-page"
                    >
                      {on ? "✓" : "+"}
                    </button>
                  </li>
                );
              })}
          </ol>
        ))}
      </div>
    </section>
  );
}
