"use client";

import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { dollars, number, period, shortDollars } from "@/lib/format";
import type { Line as Series, Measure, Point } from "@/lib/trends";

export const colour = (slot: number) => `var(--series-${slot + 1})`;

type Row = Point;

function Readout({
  active,
  label,
  payload,
  series,
  partial,
  labelOf,
}: {
  active?: boolean;
  label?: string | number;
  payload?: readonly { payload?: Row }[];
  series: Series[];
  partial: string | null;
  labelOf: (name: string) => string;
}) {
  const row = payload?.[0]?.payload;
  if (!active || !row) return null;
  return (
    <div className="rounded-lg border border-line bg-surface px-3 py-2 text-sm shadow-lg">
      <p className="mb-1 text-muted">
        {period(String(label))}
        {label === partial && ", so far"}
      </p>
      <table>
        <tbody>
          {series.map(({ slot, name }) => {
            const value = (row[`s${slot}`] ?? row[`p${slot}`]) as number | undefined;
            const sales = row[`n${slot}`] as number | undefined;
            return (
              <tr key={slot}>
                <td className="pr-2">
                  <span className="inline-block h-0.5 w-4 align-middle" style={{ background: colour(slot) }} />
                </td>
                <td className="pr-3 text-right font-semibold">{value ? dollars(value) : "No sales"}</td>
                <td className="pr-3">{labelOf(name)}</td>
                <td className="text-right text-muted">
                  {sales ? `${number(sales)} ${sales === 1 ? "sale" : "sales"}` : ""}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function TrendChart({
  rows,
  series,
  partial,
  measure,
  labelOf,
}: {
  rows: Row[];
  series: Series[];
  partial: string | null;
  measure: Measure;
  labelOf: (name: string) => string;
}) {
  // One tick per January, thinned when there are many years.
  const starts = rows.filter((r) => /-(Q1|01)$/.test(r.label)).map((r) => r.label);
  const ticks = starts.length > 1 ? starts : rows.filter((_, i) => i % 3 === 0).map((r) => r.label);
  const years = starts.length > 1;

  return (
    <div className="h-80 sm:h-105">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={rows} margin={{ top: 12, right: 12, bottom: 0, left: 0 }} accessibilityLayer>
          <CartesianGrid vertical={false} stroke="var(--line)" />
          <XAxis
            dataKey="label"
            ticks={ticks}
            interval="equidistantPreserveStart"
            minTickGap={16}
            tickMargin={8}
            tickFormatter={(v: string) => (years ? v.slice(0, 4) : period(v))}
            tick={{ fill: "var(--muted)", fontSize: 14 }}
            tickLine={false}
            axisLine={{ stroke: "var(--line)" }}
          />
          <YAxis
            width={62}
            domain={["auto", "auto"]}
            tickCount={6}
            tickFormatter={(v: number) => (measure === "price" ? shortDollars(v) : dollars(v))}
            tick={{ fill: "var(--muted)", fontSize: 14 }}
            tickLine={false}
            axisLine={false}
          />
          <Tooltip
            cursor={{ stroke: "var(--muted)", strokeWidth: 1 }}
            isAnimationActive={false}
            content={({ active, label, payload }) => (
              <Readout
                active={active}
                label={label}
                payload={payload}
                series={series}
                partial={partial}
                labelOf={labelOf}
              />
            )}
          />
          {series.flatMap(({ slot }) =>
            ["s", "p"].map((part) => (
              <Line
                key={part + slot}
                dataKey={part + slot}
                stroke={colour(slot)}
                strokeWidth={2.25}
                strokeDasharray={part === "p" ? "3 4" : undefined}
                strokeLinecap="round"
                type="linear"
                dot={false}
                activeDot={part === "s" ? { r: 4.5, stroke: "var(--surface)", strokeWidth: 2 } : false}
                connectNulls
                isAnimationActive={false}
              />
            )),
          )}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
