import type { Metadata } from "next";
import { Schibsted_Grotesk } from "next/font/google";
import Link from "next/link";
import "./globals.css";

const schibsted = Schibsted_Grotesk({ variable: "--font-schibsted", subsets: ["latin"] });

export const metadata: Metadata = {
  title: { default: "HDB Resale Trends", template: "%s | HDB Resale Trends" },
  description:
    "Resale prices of HDB flats in Singapore since 2017. Compare towns and flat types, and look up past sales by block and street.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={schibsted.variable}>
      <body className="flex min-h-dvh flex-col">
        <header className="bg-band text-band-ink">
          <nav className="wrap flex h-14 items-center gap-5" aria-label="Main">
            <Link href="/" className="mr-auto text-lg font-bold">
              HDB Resale Trends
            </Link>
            <Link href="/" className="py-2 hover:underline">
              Prices
            </Link>
            <Link href="/sales/" className="py-2 hover:underline">
              Past sales
            </Link>
          </nav>
        </header>
        <main className="flex-1">{children}</main>
        <footer className="mt-16 border-t border-line py-8 text-sm text-muted">
          <div className="wrap max-w-6xl space-y-2">
            <p>
              Contains information from{" "}
              <a
                className="underline"
                href="https://data.gov.sg/datasets/d_8b84c4ee58e3cfc0ece0d773c8ca6abc/view"
              >
                Resale flat prices from Jan 2017 onwards
              </a>
              , published by HDB on data.gov.sg under the{" "}
              <a className="underline" href="https://data.gov.sg/open-data-licence">
                Singapore Open Data Licence
              </a>
              . This is an independent site, not run by HDB.
            </p>
            <p>
              Sales are dated by registration month. Prices are medians and are not adjusted for flat age,
              remaining lease or inflation, so treat them as a guide and not a valuation.
            </p>
          </div>
        </footer>
      </body>
    </html>
  );
}
