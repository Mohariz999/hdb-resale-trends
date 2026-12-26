"use client";

export function Segmented<T extends string | number>({
  label,
  options,
  value,
  onChange,
  wide,
}: {
  label: string;
  wide?: boolean; // takes the full row on a phone
  options: { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
}) {
  return (
    <fieldset className={wide ? "col-span-2" : ""}>
      <legend className="mb-1 block text-sm leading-5 text-muted">{label}</legend>
      <div className="flex rounded-lg border border-line bg-surface p-0.5">
        {options.map((o) => (
          <button
            key={o.value}
            type="button"
            aria-pressed={o.value === value}
            onClick={() => onChange(o.value)}
            className="h-9.5 flex-1 cursor-pointer rounded-md px-3 whitespace-nowrap hover:bg-wash aria-pressed:bg-ink aria-pressed:text-page"
          >
            {o.label}
          </button>
        ))}
      </div>
    </fieldset>
  );
}

export function Select({
  id,
  label,
  value,
  onChange,
  options,
  wide,
}: {
  id: string;
  wide?: boolean;
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: { value: string; label: string }[];
}) {
  return (
    <div className={`flex flex-col ${wide ? "col-span-2" : ""}`}>
      <label htmlFor={id} className="mb-1 text-sm leading-5 text-muted">
        {label}
      </label>
      <select id={id} className="field cursor-pointer" value={value} onChange={(e) => onChange(e.target.value)}>
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  );
}

export function LoadFailed({ retry }: { retry: () => void }) {
  return (
    <div role="alert" className="rounded-lg border border-line p-6">
      <p className="font-semibold">The price data did not load.</p>
      <button type="button" onClick={retry} className="mt-2 cursor-pointer text-accent underline">
        Try again
      </button>
    </div>
  );
}
