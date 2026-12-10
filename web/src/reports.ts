import type { Env, Status } from "./env";
import { STATUS } from "./env";
import { PACKS } from "./catalog";

export const MAX_BODY = 1_500_000;

export interface ResultRow {
  id: string;
  status: Status;
  actual: string;
  detail: string;
}

export interface Report {
  agent_version: string;
  scanned_at: string;
  host: {
    hostname: string;
    machine_guid: string;
    os_name: string;
    os_build: string;
    chrome_version: string;
    edge_version: string;
  };
  pack: { pack_id: string; sha256: string; code: string; name: string; doc_version: string };
  summary: Record<"total" | Status, number>;
  results: ResultRow[];
}

export class ReportError extends Error {}

function str(v: unknown, max = 200): string {
  if (v === null || v === undefined) return "";
  return String(v).slice(0, max);
}

export function parseReport(data: unknown): Report {
  if (!data || typeof data !== "object") throw new ReportError("格式錯誤");
  const d = data as Record<string, any>;
  if (d.format !== "gcbchecker-report/1") throw new ReportError("不支援的報告格式");
  const host = d.host ?? {};
  const pack = d.pack ?? {};
  const hostname = str(host.hostname, 100).trim();
  if (!hostname) throw new ReportError("缺少電腦名稱");
  const code = str(pack.code, 20);
  if (!/^TWGCB-\d{2}-\d{3}$/.test(code)) throw new ReportError("規則包編號錯誤");
  const scanned = new Date(str(d.scanned_at, 40));
  if (Number.isNaN(scanned.getTime())) throw new ReportError("檢測時間錯誤");
  if (!Array.isArray(d.results) || d.results.length === 0 || d.results.length > 5000) throw new ReportError("缺少檢測結果");

  const seen = new Set<string>();
  const results: ResultRow[] = [];
  for (const r of d.results) {
    const id = str(r?.id, 40);
    const status = str(r?.status, 10) as Status;
    if (!id || !STATUS.includes(status)) throw new ReportError(`檢測結果格式錯誤：${id}`);
    if (!id.startsWith(code + "-")) throw new ReportError(`規則不屬於 ${code}：${id}`);
    if (seen.has(id)) continue;
    seen.add(id);
    results.push({ id, status, actual: str(r.actual, 2000), detail: str(r.detail, 500) });
  }
  const summary = { total: results.length, pass: 0, fail: 0, error: 0, manual: 0, na: 0 };
  for (const r of results) summary[r.status]++;

  return {
    agent_version: str(d.agent_version, 20),
    scanned_at: scanned.toISOString(),
    host: {
      hostname,
      machine_guid: str(host.machine_guid, 64).toLowerCase(),
      os_name: str(host.os_name, 100),
      os_build: str(host.os_build, 40),
      chrome_version: str(host.chrome_version, 40),
      edge_version: str(host.edge_version, 40),
    },
    pack: {
      pack_id: str(pack.pack_id, 60) || code,
      sha256: str(pack.sha256, 64),
      code,
      name: str(pack.name, 100) || PACKS[code]?.name || code,
      doc_version: str(pack.doc_version, 20),
    },
    summary,
    results,
  };
}

export function newId(): string {
  return crypto.randomUUID().replace(/-/g, "").slice(0, 20);
}

export async function storeReport(env: Env, unitId: string, rep: Report): Promise<{ id: string; duplicate: boolean }> {
  const now = new Date().toISOString();
  const machineKey = rep.host.machine_guid || `name:${rep.host.hostname.toLowerCase()}`;
  const hostId = newId();
  await env.DB.prepare(
    `INSERT INTO hosts (id, unit_id, machine_key, hostname, os_name, os_build, chrome_version, edge_version, last_seen)
     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
     ON CONFLICT (unit_id, machine_key) DO UPDATE SET hostname = excluded.hostname, os_name = excluded.os_name,
       os_build = excluded.os_build, chrome_version = excluded.chrome_version, edge_version = excluded.edge_version,
       last_seen = excluded.last_seen`,
  )
    .bind(hostId, unitId, machineKey, rep.host.hostname, rep.host.os_name, rep.host.os_build, rep.host.chrome_version, rep.host.edge_version, now)
    .run();
  const host = await env.DB.prepare("SELECT id FROM hosts WHERE unit_id = ? AND machine_key = ?").bind(unitId, machineKey).first<{ id: string }>();
  if (!host) throw new Error("host upsert failed");

  const existing = await env.DB.prepare("SELECT id FROM scans WHERE host_id = ? AND pack_code = ? AND scanned_at = ?")
    .bind(host.id, rep.pack.code, rep.scanned_at)
    .first<{ id: string }>();
  if (existing) return { id: existing.id, duplicate: true };

  const id = newId();
  const s = rep.summary;
  const results = JSON.stringify(rep.results.map((r) => [r.id, r.status, r.actual, r.detail]));
  await env.DB.batch([
    env.DB.prepare(
      `INSERT INTO scans (id, unit_id, host_id, pack_code, pack_id, pack_name, doc_version, pack_sha256, agent_version,
         scanned_at, received_at, total, pass, fail, error, manual, na)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
    ).bind(id, unitId, host.id, rep.pack.code, rep.pack.pack_id, rep.pack.name, rep.pack.doc_version, rep.pack.sha256,
      rep.agent_version, rep.scanned_at, now, s.total, s.pass, s.fail, s.error, s.manual, s.na),
    env.DB.prepare("INSERT INTO scan_results (scan_id, results) VALUES (?, ?)").bind(id, results),
  ]);
  return { id, duplicate: false };
}

export type StoredResult = [id: string, status: Status, actual: string, detail: string];

export async function loadResults(env: Env, scanId: string): Promise<StoredResult[]> {
  const row = await env.DB.prepare("SELECT results FROM scan_results WHERE scan_id = ?").bind(scanId).first<{ results: string }>();
  return row ? (JSON.parse(row.results) as StoredResult[]) : [];
}

/** 每日排程：刪除超過保存期限的檢測紀錄，以及已無紀錄且久未回報的電腦。 */
export async function purgeExpired(env: Env, now = new Date()): Promise<number> {
  const days = Number(env.RETENTION_DAYS) || 30;
  const cutoff = new Date(now.getTime() - days * 86400_000).toISOString();
  const old = await env.DB.prepare("SELECT id FROM scans WHERE received_at < ?").bind(cutoff).all<{ id: string }>();
  const ids = old.results.map((r) => r.id);
  for (let i = 0; i < ids.length; i += 50) {
    const chunk = ids.slice(i, i + 50);
    const marks = chunk.map(() => "?").join(",");
    await env.DB.batch([
      env.DB.prepare(`DELETE FROM scan_results WHERE scan_id IN (${marks})`).bind(...chunk),
      env.DB.prepare(`DELETE FROM scans WHERE id IN (${marks})`).bind(...chunk),
    ]);
  }
  await env.DB.prepare("DELETE FROM hosts WHERE last_seen < ? AND id NOT IN (SELECT host_id FROM scans)").bind(cutoff).run();
  return ids.length;
}
