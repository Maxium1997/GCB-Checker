import { SELF, env } from "cloudflare:test";
import { ReportError, parseReport, storeReport } from "../src/reports";
import { PACKS } from "../src/catalog";

export const BASE = "https://twgcb.example";

export async function createUnit(id = "unit-a", name = "測試單位") {
  await env.DB.prepare("INSERT INTO units (id, name, created_at) VALUES (?, ?, ?)").bind(id, name, new Date().toISOString()).run();
  return id;
}

export function payload(opts: { code?: string; scannedAt?: string; hostname?: string; guid?: string; fails?: number } = {}) {
  const code = opts.code ?? "TWGCB-02-003";
  const ids = Object.keys(PACKS[code].rules);
  const fails = opts.fails ?? 3;
  const results = ids.map((id, i) => ({ id, status: i < fails ? "fail" : "pass", actual: i < fails ? "未設定" : "1", detail: "" }));
  return {
    format: "gcbchecker-report/1",
    agent_version: "2.0.0",
    scanned_at: opts.scannedAt ?? "2026-12-10T10:00:00+08:00",
    host: {
      hostname: opts.hostname ?? "PC-001",
      machine_guid: opts.guid ?? "1111-2222",
      os_name: "Windows 11 專業版",
      os_build: "26100",
      installation_type: "Client",
      products: ["windows11", "chrome"],
      chrome_version: "143.0",
      edge_version: "",
    },
    pack: { pack_id: PACKS[code].pack_id, sha256: PACKS[code].sha256, code, name: PACKS[code].name, doc_version: PACKS[code].doc_version },
    summary: { total: results.length, pass: results.length - fails, fail: fails, error: 0, manual: 0, na: 0 },
    results,
  };
}

/** 匯入一份報告（與單位頁上傳 .json 相同的處理），回傳仿 API 的狀態碼。 */
export async function post(unitId: string, body: unknown): Promise<Response> {
  try {
    const saved = await storeReport(env, unitId, parseReport(body));
    return Response.json({ id: saved.id, duplicate: saved.duplicate }, { status: saved.duplicate ? 200 : 201 });
  } catch (e) {
    if (e instanceof ReportError) return Response.json({ error: e.message }, { status: 400 });
    throw e;
  }
}

export function get(path: string, user = "admin@example.com") {
  return SELF.fetch(BASE + path, { headers: { "x-dev-user": user }, redirect: "manual" });
}

export function form(path: string, data: Record<string, string>, user = "admin@example.com") {
  return SELF.fetch(BASE + path, {
    method: "POST",
    headers: { "x-dev-user": user, origin: BASE, "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams(data).toString(),
    redirect: "manual",
  });
}
