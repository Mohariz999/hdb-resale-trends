import { Blocks } from "@/components/blocks";
import { TrendsExplorer } from "@/components/trends-explorer";

export default function Home() {
  return (
    <>
      <div className="overflow-hidden bg-band text-band-ink">
        <div className="wrap flex items-end justify-between gap-8">
          <div className="max-w-xl py-10 sm:py-14">
            <h1 className="text-4xl leading-tight font-bold text-balance sm:text-5xl">What HDB flats resell for</h1>
            <p className="mt-4 text-lg">
              Resale prices registered since 2017, updated daily. Compare towns and flat types, or look up what sold on
              a street.
            </p>
          </div>
          <Blocks className="hidden w-full max-w-md shrink-0 md:block" />
        </div>
      </div>
      <TrendsExplorer />
    </>
  );
}
