import { afterEach, expect, it, vi } from "vitest";
import { fetchSiteData } from "../src/lib/site-data";

const signal = new AbortController().signal;
afterEach(() => vi.unstubAllGlobals());

it.each(["trends.json", "sales/bedok.json"])("loads %s from the selected version", async (name) => {
  const fetch = vi.fn().mockResolvedValueOnce(Response.json({ build_id: "build-1" }))
    .mockResolvedValueOnce(Response.json({ count: 42 }));
  vi.stubGlobal("fetch", fetch);
  expect(await fetchSiteData(`/data/${name}`, signal)).toEqual({ count: 42 });
  expect(fetch).toHaveBeenNthCalledWith(1, "/data/current.json", { signal });
  expect(fetch).toHaveBeenNthCalledWith(2, `/data/versions/build-1/${name}`, { signal });
});

it("supports local exports without a pointer", async () => {
  const fetch = vi.fn().mockResolvedValueOnce(new Response(null, { status: 404 }))
    .mockResolvedValueOnce(Response.json({ count: 42 }));
  vi.stubGlobal("fetch", fetch);
  await fetchSiteData("/data/trends.json", signal);
  expect(fetch).toHaveBeenLastCalledWith("/data/trends.json", { signal });
});

it.each([Response.json({ build_id: "../old" }), new Response(null, { status: 503 })])(
  "does not silently use stale data on a broken pointer",
  async (response) => {
    const fetch = vi.fn().mockResolvedValueOnce(response);
    vi.stubGlobal("fetch", fetch);
    await expect(fetchSiteData("/data/trends.json", signal)).rejects.toThrow();
    expect(fetch).toHaveBeenCalledTimes(1);
  },
);
