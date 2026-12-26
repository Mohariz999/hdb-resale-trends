import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { SalesSearch } from "@/components/sales-search";
import { TOWNS, slug, townFromSlug } from "@/lib/towns";

type Props = { params: Promise<{ town: string }> };

export const dynamicParams = false;

export function generateStaticParams() {
  return TOWNS.map((town) => ({ town: slug(town) }));
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const town = townFromSlug((await params).town);
  return {
    title: `${town} past sales`,
    description: `HDB resale transactions in ${town} since 2017, by block, street and flat type.`,
  };
}

export default async function TownSales({ params }: Props) {
  const { town: value } = await params;
  const town = townFromSlug(value);
  if (!town) notFound();
  return (
    <div className="wrap pt-8">
      <Link href="/sales/" className="inline-block py-2 text-accent hover:underline">
        All towns
      </Link>
      <h1 className="text-3xl font-bold sm:text-4xl">Past sales in {town}</h1>
      <SalesSearch slug={value} />
    </div>
  );
}
