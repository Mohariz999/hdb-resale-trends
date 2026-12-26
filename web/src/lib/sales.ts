export type TownFile = {
  town: string;
  count: number;
  text: Record<string, string[]>;
  columns: Record<string, number[]>;
};

export type Sale = {
  id: number;
  month: string;
  flatType: string;
  block: string;
  street: string;
  storey: string;
  sqm: number;
  model: string;
  leaseMonths: number;
  price: number;
};

/** Turn the column-by-column file back into one object per sale. */
export function unpack(file: TownFile): Sale[] {
  const { text, columns } = file;
  return Array.from({ length: file.count }, (_, id) => {
    const sale: Record<string, string | number> = { id };
    for (const name in columns) {
      const value = columns[name][id];
      sale[name] = text[name] ? text[name][value] : value;
    }
    return sale as Sale;
  });
}

// HDB shortens street names. People type the long form.
const SHORT: Record<string, string> = {
  avenue: "ave",
  bukit: "bt",
  central: "ctrl",
  close: "cl",
  commonwealth: "c'wealth",
  crescent: "cres",
  drive: "dr",
  gardens: "gdns",
  garden: "gdn",
  heights: "hts",
  jalan: "jln",
  kampong: "kg",
  lorong: "lor",
  market: "mkt",
  north: "nth",
  park: "pk",
  place: "pl",
  road: "rd",
  saint: "st.",
  south: "sth",
  street: "st",
  tanjong: "tg",
  terrace: "ter",
  upper: "upp",
};

const words = (text: string) => text.toLowerCase().replaceAll("\u2019", "'").split(/[\s,]+/).filter(Boolean);

/** Every typed word must start a word of the address, in its long or short form. */
export function addressMatcher(query: string): (sale: { block: string; street: string }) => boolean {
  const wanted = words(query)
    .filter((w) => w !== "blk" && w !== "block")
    .map((w) => [w, SHORT[w]].filter(Boolean));
  const last = wanted.length - 1;
  return ({ block, street }) => {
    const address = words(`${block} ${street}`);
    return wanted.every((forms, i) =>
      // The word still being typed may be incomplete. Earlier numbers must match in full, so
      // "ave 1 " does not find "ave 10".
      forms.some((f) => address.some((a) => (i < last && /^\d/.test(f) ? a === f : a.startsWith(f)))),
    );
  };
}

export function median(values: number[]): number | null {
  if (!values.length) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const mid = sorted.length >> 1;
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}
