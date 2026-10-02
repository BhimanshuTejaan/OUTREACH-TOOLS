// Test only: no paid Actor runs or real Apify requests.
const originalFetch = globalThis.fetch;
globalThis.fetch = async function (input, options) {
  const url = new URL(typeof input === "string" ? input : input.url || String(input));
  if (url.origin !== "https://api.apify.com") return originalFetch(input, options);
  if (url.pathname === "/v2/actor-runs/fixtureRun") return Response.json({ data: { status: "SUCCEEDED", defaultDatasetId: "fixtureDataset" } });
  if (url.pathname === "/v2/datasets/fixtureDataset/items") return Response.json([{ transcript: "Existing Apify transcript fixture." }]);
  throw new Error("Unexpected paid-provider request during the test.");
};
