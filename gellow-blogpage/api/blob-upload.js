// Quarantined until uploads have server-side authentication and authorization.
// Do not parse the body, import the Blob SDK, or issue tokens on this endpoint.
export default async function handler(_request, response) {
  const payload = { error: "legacy upload endpoint disabled" };
  if (response && typeof response.status === "function") {
    response.setHeader("Content-Type", "application/json; charset=utf-8");
    response.setHeader("Cache-Control", "no-store");
    return response.status(403).json(payload);
  }
  return new Response(JSON.stringify(payload), {
    status: 403,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
    },
  });
}
