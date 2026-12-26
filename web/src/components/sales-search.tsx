"use client";

import { useDeferredValue, useMemo, useState } from "react";
import { CartesianGrid, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from "recharts";
import { dollars, lease, number, period, shortDollars } from "@/lib/format";
import { type Sale, type TownFile, addressMatcher, median, unpack } from "@/lib/sales";
import { FLAT_TYPES, flatTypeLabel } from "@/lib/towns";
import { useJson } from "@/lib/use-json";
import { LoadFailed, Select } from "./controls";

const PAGE = 50;
const MAX_DOTS = 1500;

type Sort = "newest" | "highest" | "lowest";
const ORDER: Record<Sort, (a: Sale, b: Sale) => number> = {
  newest: (a, b) => a.id - b.id, // the file is already newest first
  highest: (a, b) => b.price - a.price || a.id - b.id,
  lowest: (a, b) => a.price - b.price || a.id - b.id,
};

export function SalesSearch({ slug }: { slug: string }) {
  const { data, failed, retry } = useJson<TownFile>(`/data/sales/${slug}.json`);
  const [query, setQuery] = useState("");
  const [flatType, setFlatType] = useState("");
  const [sort, setSort] = useState<Sort>("newest");
  const [shown, setShown] = useState(PAGE);
  const deferred = useDeferredValue(query);

  const sales = useMemo(() => (data ? unpack(data) : []), [data]);
  const found = useMemo(() => {
    const matches = addressMatcher(deferred);
    return sales.filter((s) => (!flatType || s.flatType === flatType) && matches(s)).sort(ORDER[sort]);
  }, [sales, deferred, flatType, sort]);

  const types = FLAT_TYPES.filter((t) => !data || data.text.flatType.includes(t));
  const reset = () => setShown(PAGE);

  return (
    <>
      <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-[1fr_auto_auto]">
        <div className="col-span-2 flex flex-col sm:col-span-1">
          <label htmlFor="address" className="mb-1 text-sm text-muted">
            Block or street
          </label>
          <input
            id="address"
            type="search"
            className="field w-full"
            placeholder={data?.count ? `e.g. ${sales[0].block} ${sales[0].street}` : ""}
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              reset();
            }}
          />
        </div>
        <Select
          id="type"
          label="Flat type"
          value={flatType}
          onChange={(v) => {
            setFlatType(v);
            reset();
          }}
          options={[{ value: "", label: "All types" }, ...types.map((t) => ({ value: t, label: flatTypeLabel(t) }))]}
        />
        <Select
          id="sort"
          label="Sort by"
          value={sort}
          onChange={(v) => {
            setSort(v as Sort);
            reset();
          }}
          options={[
            { value: "newest", label: "Newest" },
            { value: "highest", label: "Highest price" },
            { value: "lowest", label: "Lowest price" },
          ]}
        />
      </div>

      {failed && (
        <div className="pt-6">
          <LoadFailed retry={retry} />
        </div>
      )}
      {!failed && !data && (
        <p role="status" className="mt-6 flex h-60 items-center justify-center rounded-lg bg-wash text-muted">
          Loading sales
        </p>
      )}
      {data && <Summary found={found} />}
      {data && found.length > 0 && (
        <>
          <Dots found={found} />
          <SalesTable sales={found.slice(0, shown)} />
          {found.length > shown && (
            <button type="button" onClick={() => setShown((n) => n + PAGE)} className="field mt-4 w-full cursor-pointer hover:bg-wash sm:w-auto sm:px-6">
              Show {Math.min(PAGE, found.length - shown)} more
            </button>
          )}
        </>
      )}
    </>
  );
}

function Summary({ found }: { found: Sale[] }) {
  if (!found.length) {
    return <p className="mt-6 rounded-lg bg-wash p-6">No sales match. Try only the block number or part of the street name.</p>;
  }
  const middle = median(found.map((s) => s.price))!;
  const newest = found.reduce((a, b) => (b.id < a.id ? b : a));
  return (
    <p className="mt-6 text-lg" aria-live="polite">
      <strong>{number(found.length)}</strong> {found.length === 1 ? "sale" : "sales"} since 2017, median{" "}
      <strong>{dollars(middle)}</strong>. The latest was registered in {period(newest.month)}.
    </p>
  );
}

const monthNumber = (month: string) => Number(month.slice(0, 4)) + (Number(month.slice(5)) - 1) / 12;

function Dots({ found }: { found: Sale[] }) {
  if (found.length > MAX_DOTS) {
    return <p className="mt-2 text-muted">Search for a street or block to see its prices on a chart.</p>;
  }
  const points = found.map((sale) => ({ x: monthNumber(sale.month), y: sale.price, sale }));
  const lastYear = Math.ceil(Math.max(...points.map((p) => p.x)) + 0.01);
  return (
    <div className="mt-4 h-64">
      <ResponsiveContainer width="100%" height="100%">
        <ScatterChart margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke="var(--line)" />
          <XAxis
            type="number"
            dataKey="x"
            domain={[2017, lastYear]}
            ticks={Array.from({ length: lastYear - 2016 }, (_, i) => 2017 + i)}
            interval="equidistantPreserveStart"
            minTickGap={16}
            tickMargin={8}
            tickFormatter={(v: number) => String(v)}
            tick={{ fill: "var(--muted)", fontSize: 14 }}
            tickLine={false}
            axisLine={{ stroke: "var(--line)" }}
          />
          <YAxis
            type="number"
            dataKey="y"
            width={62}
            domain={["auto", "auto"]}
            tickFormatter={shortDollars}
            tick={{ fill: "var(--muted)", fontSize: 14 }}
            tickLine={false}
            axisLine={false}
          />
          <Tooltip
            isAnimationActive={false}
            cursor={false}
            content={({ active, payload }) => {
              const sale = (payload?.[0]?.payload as { sale?: Sale } | undefined)?.sale;
              if (!active || !sale) return null;
              return (
                <div className="rounded-lg border border-line bg-surface px-3 py-2 text-sm shadow-lg">
                  <p className="text-base font-semibold">{dollars(sale.price)}</p>
                  <p>
                    {sale.block} {sale.street}
                  </p>
                  <p className="text-muted">
                    {flatTypeLabel(sale.flatType)}, floors {sale.storey}, {period(sale.month)}
                  </p>
                </div>
              );
            }}
          />
          <Scatter
            data={points}
            isAnimationActive={false}
            shape={({ cx, cy }: { cx?: number; cy?: number }) => (
              <g>
                <circle cx={cx} cy={cy} r={12} fill="transparent" />
                <circle cx={cx} cy={cy} r={4} fill="var(--bar)" fillOpacity={0.55} />
              </g>
            )}
          />
        </ScatterChart>
      </ResponsiveContainer>
    </div>
  );
}

function SalesTable({ sales }: { sales: Sale[] }) {
  return (
    <table className="mt-6 w-full text-left">
      <thead className="border-b border-line text-sm text-muted max-md:sr-only">
        <tr>
          {["Registered", "Address", "Flat type", "Floors", "Size", "Lease left"].map((h) => (
            <th key={h} className="py-2 pr-4 font-normal">
              {h}
            </th>
          ))}
          <th className="py-2 pr-4 text-right font-normal">Per sqm</th>
          <th className="py-2 text-right font-normal">Price</th>
        </tr>
      </thead>
      <tbody>
        {sales.map((s) => (
          <tr
            key={s.id}
            className="border-b border-line max-md:grid max-md:grid-cols-[minmax(0,1fr)_auto] max-md:gap-x-4 max-md:py-3 md:*:py-2.5"
          >
            <td className="whitespace-nowrap md:pr-4 max-md:order-3 max-md:text-muted">{period(s.month)}</td>
            <td className="max-md:order-1 max-md:font-semibold md:pr-4">
              {s.block} {s.street}
            </td>
            <td className="max-md:order-5 md:pr-4 md:whitespace-nowrap">
              {flatTypeLabel(s.flatType)}
              <span className="md:hidden">
                , floors {s.storey}, {s.sqm} sqm
              </span>
            </td>
            <td className="whitespace-nowrap max-md:hidden md:pr-4">{s.storey}</td>
            <td className="whitespace-nowrap max-md:hidden md:pr-4">{s.sqm} sqm</td>
            <td className="whitespace-nowrap max-md:order-6 max-md:text-right max-md:text-muted md:pr-4">
              {lease(s.leaseMonths)}
              <span className="md:hidden"> left</span>
            </td>
            <td className="text-right whitespace-nowrap max-md:order-4 max-md:text-muted md:pr-4">
              {dollars(s.price / s.sqm)}
              <span className="md:hidden"> per sqm</span>
            </td>
            <td className="text-right font-semibold max-md:order-2">{dollars(s.price)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
