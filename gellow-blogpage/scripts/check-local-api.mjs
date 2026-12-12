import assert from "node:assert/strict";
import { createServer } from "vitepress";

assert.ok(process.env.GELLOW_DEV_API_PORT, "Run backend/check_local.py with its temporary database");
const server = await createServer(process.cwd(), { host: "127.0.0.1", port: 5173, preTransformRequests: false, watch: null });
try {
  await server.listen();
  const origin = "http://127.0.0.1:" + server.httpServer.address().port;
  const request = (path, init) => fetch(origin + path, init);
  assert.equal((await request("/arcade.html")).status, 200);
  assert.equal((await (await request("/api/health")).json()).ok, true);
  assert.deepEqual(await (await request("/api/content/public")).json(), { posts: [], settings: {} });
  const submit = score => request("/api/scores", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name: "smoke", score }),
  });
  assert.equal((await submit(30)).status, 201);
  assert.equal((await submit(-1)).status, 400);
  const scores = await (await request("/api/scores?limit=1")).json();
  assert.equal(scores.scores[0].score, 30);
  const missing = await request("/api/attachments/999/demo.txt");
  assert.equal(missing.status, 404);
  assert.equal(missing.headers.get("content-type"), "application/json");
  await server.waitForRequestsIdle();
  console.log("VitePress -> Flask -> SQLite OK");
} finally {
  server.httpServer.closeAllConnections();
  await server.close();
}
