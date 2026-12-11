import { describe, expect, it } from "vitest";
import { SELF, env } from "cloudflare:test";
import { createUnit, payload, post } from "./helpers";
import { purgeExpired } from "../src/reports";

describe("匯入檢測報告", () => {
  it("存下回報、重送不重複", async () => {
    const key = await createUnit();
    const res = await post(key, payload());
    expect(res.status).toBe(201);
    const { id } = await res.json<{ id: string }>();
    const scan = await env.DB.prepare("SELECT * FROM scans WHERE id = ?").bind(id).first<Record<string, unknown>>();
    expect(scan).toMatchObject({ unit_id: "unit-a", pack_code: "TWGCB-02-003", total: 33, pass: 30, fail: 3, error: 0 });
    const again = await post(key, payload());
    expect(again.status).toBe(200);
    expect(await again.json()).toEqual({ id, duplicate: true });
    const hosts = await env.DB.prepare("SELECT COUNT(*) AS n FROM hosts").first<{ n: number }>();
    expect(hosts?.n).toBe(1);
  });

  it("以伺服器重算的數量為準", async () => {
    const key = await createUnit();
    const p = payload({ fails: 5 });
    p.summary = { total: 33, pass: 33, fail: 0, error: 0, manual: 0, na: 0 };
    const { id } = await (await post(key, p)).json<{ id: string }>();
    const scan = await env.DB.prepare("SELECT pass, fail FROM scans WHERE id = ?").bind(id).first();
    expect(scan).toEqual({ pass: 28, fail: 5 });
  });

  it("回報 API 已移除", async () => {
    const res = await SELF.fetch("https://twgcb.example/api/v1/reports", { method: "POST", body: "{}" });
    expect(res.status).toBe(404);
  });

  it("拒絕格式錯誤的報告", async () => {
    const key = await createUnit();
    expect((await post(key, { format: "x" })).status).toBe(400);
    const p = payload();
    p.results[0].id = "TWGCB-01-010-0001";
    expect((await post(key, p)).status).toBe(400);
    const q = payload();
    (q.results[0] as { status: string }).status = "ok";
    expect((await post(key, q)).status).toBe(400);
  });
});

describe("保存期限", () => {
  it("刪除超過 30 天的紀錄與閒置電腦", async () => {
    const key = await createUnit();
    await post(key, payload({ scannedAt: "2026-10-01T10:00:00+08:00" }));
    await post(key, payload({ scannedAt: "2026-12-01T10:00:00+08:00", hostname: "PC-002", guid: "3333" }));
    const old = new Date(Date.now() - 40 * 86400_000).toISOString();
    await env.DB.prepare("UPDATE scans SET received_at = ? WHERE scanned_at < '2026-11-01'").bind(old).run();
    await env.DB.prepare("UPDATE hosts SET last_seen = ? WHERE hostname = 'PC-001'").bind(old).run();
    expect(await purgeExpired(env)).toBe(1);
    const left = await env.DB.prepare("SELECT (SELECT COUNT(*) FROM scans) AS s, (SELECT COUNT(*) FROM scan_results) AS r, (SELECT COUNT(*) FROM hosts) AS h").first();
    expect(left).toEqual({ s: 1, r: 1, h: 1 });
  });
});
