export const ALL_TOWNS = "Singapore";

/** HDB's 26 towns, as the pipeline names them. Each has a page and a data file. */
export const TOWNS = [
  "Ang Mo Kio",
  "Bedok",
  "Bishan",
  "Bukit Batok",
  "Bukit Merah",
  "Bukit Panjang",
  "Bukit Timah",
  "Central Area",
  "Choa Chu Kang",
  "Clementi",
  "Geylang",
  "Hougang",
  "Jurong East",
  "Jurong West",
  "Kallang/Whampoa",
  "Marine Parade",
  "Pasir Ris",
  "Punggol",
  "Queenstown",
  "Sembawang",
  "Sengkang",
  "Serangoon",
  "Tampines",
  "Toa Payoh",
  "Woodlands",
  "Yishun",
];

export const FLAT_TYPES = [
  "1 ROOM",
  "2 ROOM",
  "3 ROOM",
  "4 ROOM",
  "5 ROOM",
  "EXECUTIVE",
  "MULTI-GENERATION",
];

export const slug = (town: string) =>
  town
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");

export const townFromSlug = (value: string) => [ALL_TOWNS, ...TOWNS].find((t) => slug(t) === value);

/** "4 ROOM" -> "4-room", "EXECUTIVE" -> "Executive" */
export function flatTypeLabel(type: string): string {
  const text = type.toLowerCase().replace(" room", "-room");
  return text[0].toUpperCase() + text.slice(1);
}
