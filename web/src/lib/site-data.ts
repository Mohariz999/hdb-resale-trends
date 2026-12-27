export async function fetchSiteData<T>(url: string, signal: AbortSignal): Promise<T> {
  const current = await fetch("/data/current.json", { signal });
  // Local exports and sites awaiting their first versioned publish use the original paths.
  if (current.status !== 404) {
    if (!current.ok) throw new Error(String(current.status));
    const { build_id } = await current.json();
    if (typeof build_id !== "string" || !/^[a-zA-Z0-9_-]+$/.test(build_id)) {
      throw new Error("Invalid data version");
    }
    url = url.replace("/data/", `/data/versions/${build_id}/`);
  }
  const response = await fetch(url, { signal });
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}
