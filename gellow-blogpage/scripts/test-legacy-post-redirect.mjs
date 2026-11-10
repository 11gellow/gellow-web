import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";
import { parse } from "@vue/compiler-sfc";
import { transformSync } from "esbuild";

// Execute the actual component script with only framework/browser dependencies stubbed.
const source = readFileSync(new URL("../.vitepress/theme/components/BlogPost.vue", import.meta.url), "utf8");
const { descriptor } = parse(source);
assert.ok(descriptor.scriptSetup);
const transformed = transformSync(descriptor.scriptSetup.content, { loader: "ts", format: "esm" }).code;
const script = transformed.replace(/^import .* from .*;\r?$/gm, "");
assert.ok(!/^import /m.test(script));
const posts = [{ slug: "hello", url: "/posts/hello.html" }, { slug: "café", url: "/posts/cafe.html" }];
const cases = [
 ["?slug=hello", "/posts/hello.html"],
 ["?slug=%20hello%20", "/posts/hello.html"],
 ["?slug=cafe%CC%81", "/posts/cafe.html"],
 ["?slug=missing", null], ["", null],
];
for (const [search, expected] of cases) {
 const visited = [];
 const context = {
  posts, location: { search }, URLSearchParams,
  ref: value => ({ value }),
  useRouter: () => ({ go: url => { visited.push(url); } }),
  onMounted: callback => callback(),
 };
 vm.runInNewContext(script + "\nglobalThis.observed = {message: message.value, destination: destination.value};", context);
 assert.equal(visited.length, expected === null ? 0 : 1);
 if (expected !== null) {
  assert.equal(visited[0], expected);
  assert.equal(context.observed.destination, expected);
 } else {
  assert.equal(context.observed.destination, "/");
  assert.match(context.observed.message, /没有找到/);
 }
}
console.log("Actual legacy post bridge: known/trim/NFC/missing/empty cases passed (5).");
