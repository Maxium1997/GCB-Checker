import { beforeEach } from "vitest";
import { applyD1Migrations, env } from "cloudflare:test";

await applyD1Migrations(env.DB, env.TEST_MIGRATIONS);

beforeEach(async () => {
  await env.DB.batch(["scan_results", "scans", "hosts", "unit_members", "units"].map((t) => env.DB.prepare(`DELETE FROM ${t}`)));
  await env.BUCKET.delete("agent/GCBChecker.zip");
});
