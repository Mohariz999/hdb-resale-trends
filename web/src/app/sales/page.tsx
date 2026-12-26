import type { Metadata } from "next";
import Link from "next/link";
import { TOWNS, slug } from "@/lib/towns";

export const metadata: Metadata = {
  title: "Past sales",
  description: "Look up HDB resale transactions since 2017 by town, block and street.",
};

export default function SalesIndex() {
  return (
    <div className="wrap pt-10">
      <h1 className="text-3xl font-bold sm:text-4xl">Past sales</h1>
      <p className="mt-2 text-lg text-muted">Choose a town, then search by block or street.</p>
      <ul className="mt-6 grid grid-cols-2 gap-x-8 sm:grid-cols-3 lg:grid-cols-4">
        {TOWNS.map((town) => (
          <li key={town} className="border-b border-line">
            <Link href={`/sales/${slug(town)}/`} className="block py-3 text-lg hover:underline">
              {town}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
