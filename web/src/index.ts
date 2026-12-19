import { Hono } from "hono";
import type { Context } from "hono";
import { bodyLimit } from "hono/body-limit";
import type { AppEnv, Env } from "./env";
import { STATUS_LABEL } from "./env";
import { currentUser } from "./auth";
import { MAX_BODY, ReportError, loadResults, parseReport, purgeExpired, storeReport } from "./reports";
import { AGENT_KEY, agentZipWithConfig } from "./zip";
import { agentInfo, syncAgentFromGitHub, type SyncResult } from "./agent";
import { PACKS, SCOPES, scopeOf, type Scope } from "./catalog";
import { launcherCmd, launcherName, publicOrigin, runScript } from "./runscript";
import { SITE, fmtTime, layout } from "./views/layout";
import { docsPage, downloadPage, homePage } from "./views/public";
import {
  agentPage, comparePage, uploadResultPage, type UploadRow, hostPage, messagePage, scanPage, unitPage, unitsPage,
  type HostRow, type MemberRow, type ScanRow, type UnitRow,
} from "./views/manage";

import { SITE_JS } from "./sitejs";
import { SECURITY_TXT } from "./security-txt";

const PURGE_CRON = "0 18 * * *";
const app = new Hono<AppEnv>();

app.use("*", async (c, next) => {
  c.set("viewer", await currentUser(c.req.raw, c.env).catch(() => null));
  await next();
  c.header("x-content-type-options", "nosniff");
  c.header("referrer-policy", "same-origin");
  c.header("permissions-policy", "camera=(), microphone=(), geolocation=(), payment=(), usb=()");
  if (c.res.headers.get("content-type")?.startsWith("text/html")) {
    c.header("x-frame-options", "DENY");
    c.header("content-security-policy", csp(c.env.ACCESS_TEAM_DOMAIN));
  }
});

/** 頁面只載入本站腳本（加上 Cloudflare Web Analytics 自動注入的統計腳本）；樣式含行內 style 與 Google Fonts。表單可能被 Access 轉去登入頁。 */
function csp(accessTeam?: string): string {
  const access = accessTeam ? ` https://${accessTeam}` : "";
  return [
    "default-src 'self'",
    "script-src 'self' https://static.cloudflareinsights.com",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
    "font-src https://fonts.gstatic.com",
    "img-src 'self' data:",
    "connect-src 'self' https://cloudflareinsights.com",
    "object-src 'none'",
    "base-uri 'none'",
    `form-action 'self'${access}`,
    "frame-ancestors 'none'",
  ].join("; ");
}

app.get("/site.js", (c) =>
  c.body(SITE_JS, 200, { "content-type": "text/javascript; charset=utf-8", "cache-control": "public, max-age=300" }),
);

app.get("/.well-known/security.txt", (c) => c.text(SECURITY_TXT));

// ── 公開頁面 ──────────────────────────────────────────────
app.get("/", async (c) => {
  return c.html(layout("首頁", "home", c.get("viewer"), homePage(!!(await agentInfo(c.env))), {
    path: "/",
    desc: "政府組態基準（TWGCB）檢測：下載單機檢測程式，檢查 Windows 11／10、Chrome、Edge 設定是否符合資安院基準。",
  }));
});

app.get("/download", async (c) => {
  const info = await agentInfo(c.env);
  return c.html(layout("檢測程式", "download", c.get("viewer"), downloadPage(info, !!c.get("viewer")?.superAdmin, publicOrigin(c.req.url)), {
    path: "/download",
    desc: "下載 TWGCB 檢測程式，在 Windows 電腦上單機執行，檢查作業系統與瀏覽器的政府組態基準設定。",
  }));
});

app.get("/run.ps1", async (c) => {
  const origin = publicOrigin(c.req.url);
  const info = await agentInfo(c.env);
  return c.body(runScript(origin, scopeOf(c.req.query("scope")), info?.exeSha256), 200, {
    "content-type": "text/plain; charset=utf-8",
    "cache-control": "no-cache",
  });
});

app.get("/download/:file{GCBChecker(-OS|-Chrome|-Edge)?\\.cmd}", (c) => {
  const scope = (Object.keys(SCOPES) as Scope[]).find((k) => launcherName(k) === c.req.param("file")) ?? "all";
  return c.body(launcherCmd(publicOrigin(c.req.url), scope), 200, {
    "content-type": "application/octet-stream",
    "content-disposition": `attachment; filename="${launcherName(scope)}"`,
    "cache-control": "no-cache",
  });
});

app.get("/download/:file{GCBChecker(-OS|-Chrome|-Edge)?\\.zip}", async (c) => {
  const scope = (Object.keys(SCOPES) as Scope[]).find((k) => SCOPES[k].file === c.req.param("file")) ?? "all";
  if (scope === "all") {
    const obj = await c.env.BUCKET.get(AGENT_KEY);
    if (!obj) return c.notFound();
    return new Response(obj.body, {
      headers: {
        "content-type": "application/zip",
        "content-length": String(obj.size),
        "content-disposition": 'attachment; filename="GCBChecker.zip"',
        "cache-control": "no-cache",
      },
    });
  }
  const res = await agentZipWithConfig(c.env.BUCKET, { packs: SCOPES[scope].codes });
  if (!res) return c.notFound();
  res.headers.set("content-disposition", `attachment; filename="${SCOPES[scope].file}"`);
  res.headers.set("cache-control", "no-cache");
  return res;
});

app.get("/docs", (c) => c.html(layout("文件中心", "docs", c.get("viewer"), docsPage(), {
  path: "/docs",
  desc: "國家資通安全研究院政府組態基準（GCB）正式文件與部署資源整理，可依名稱或 TWGCB-ID 搜尋。",
})));

// ── 搜尋引擎 ─────────────────────────────────────
app.get("/robots.txt", (c) =>
  c.text(`User-agent: *\nDisallow: /manage\nDisallow: /api/\nDisallow: /run.ps1\n\nSitemap: ${SITE}/sitemap.xml\n`),
);

app.get("/sitemap.xml", (c) =>
  c.body(
    `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${["/", "/download", "/docs"]
      .map((p) => `<url><loc>${SITE}${p}</loc></url>`)
      .join("\n")}\n</urlset>\n`,
    200,
    { "content-type": "application/xml; charset=utf-8" },
  ),
);

// ── 健康檢查 ─────────────────────────────────────
app.get("/api/v1/health", (c) => c.json({ ok: true }));

// ── 管理頁面（Cloudflare Access 保護 /manage） ─────────────
const manage = new Hono<AppEnv>();

manage.use("*", async (c, next) => {
  const user = c.get("viewer");
  if (!user) return c.html(layout("單位管理", "manage", null, messagePage("需要登入", "請透過 Cloudflare Access 登入後再使用單位管理。")), 401);
  if (c.req.method !== "GET" && c.req.method !== "HEAD") {
    const origin = c.req.header("origin");
    if (origin && origin !== publicOrigin(c.req.url)) return c.text("Forbidden", 403);
    if (!origin && !(c.req.header("sec-fetch-site") ?? "same-origin").startsWith("same")) return c.text("Forbidden", 403);
  }
  c.set("user", user);
  await next();
});

type MC = Context<AppEnv>;

async function roleIn(c: MC, unitId: string): Promise<string | null> {
  const user = c.get("user");
  if (user.superAdmin) return "super";
  const m = await c.env.DB.prepare("SELECT role FROM unit_members WHERE unit_id = ? AND email = ?").bind(unitId, user.email).first<{ role: string }>();
  return m?.role ?? null;
}

function page(c: MC, title: string, body: Parameters<typeof layout>[3], status: 200 | 403 | 404 | 400 = 200) {
  return c.html(layout(title, "manage", c.get("user"), body), status);
}

function denied(c: MC) {
  return page(c, "無權限", messagePage("無權限", "你不是這個單位的成員。"), 403);
}

manage.get("/", async (c) => {
  const user = c.get("user");
  const sql = `SELECT u.id, u.name, ${user.superAdmin ? "'super'" : "m.role"} AS role,
      (SELECT COUNT(*) FROM hosts h WHERE h.unit_id = u.id) AS hosts,
      (SELECT COUNT(*) FROM scans s WHERE s.unit_id = u.id) AS scans
    FROM units u ${user.superAdmin ? "" : "JOIN unit_members m ON m.unit_id = u.id AND m.email = ?"} ORDER BY u.name`;
  const stmt = c.env.DB.prepare(sql);
  const units = await (user.superAdmin ? stmt : stmt.bind(user.email)).all<UnitRow>();
  return page(c, "單位管理", unitsPage(units.results, user.superAdmin));
});

manage.post("/units", async (c) => {
  if (!c.get("user").superAdmin) return denied(c);
  const form = await c.req.formData();
  const id = String(form.get("id") ?? "").trim().toLowerCase();
  const name = String(form.get("name") ?? "").trim().slice(0, 60);
  const admin = String(form.get("admin") ?? "").trim().toLowerCase();
  if (!/^[a-z0-9-]{2,40}$/.test(id) || !name) return page(c, "新增單位", messagePage("新增失敗", "代號需為 2–40 個英數小寫或連字號。"), 400);
  const exists = await c.env.DB.prepare("SELECT 1 FROM units WHERE id = ?").bind(id).first();
  if (exists) return page(c, "新增單位", messagePage("新增失敗", "代號已被使用。"), 400);
  const stmts = [c.env.DB.prepare("INSERT INTO units (id, name, created_at) VALUES (?, ?, ?)").bind(id, name, new Date().toISOString())];
  if (admin.includes("@")) stmts.push(c.env.DB.prepare("INSERT INTO unit_members (unit_id, email, role) VALUES (?, ?, 'admin')").bind(id, admin));
  await c.env.DB.batch(stmts);
  return c.redirect(`/manage/units/${id}`, 303);
});

manage.get("/units/:id", async (c) => {
  const id = c.req.param("id");
  const role = await roleIn(c, id);
  if (!role) return denied(c);
  const unit = await c.env.DB.prepare("SELECT id, name FROM units WHERE id = ?").bind(id).first<{ id: string; name: string }>();
  if (!unit) return c.notFound();
  const [hosts, latest, members] = await c.env.DB.batch([
    c.env.DB.prepare("SELECT id, hostname, os_name, os_build, chrome_version, edge_version, last_seen FROM hosts WHERE unit_id = ? ORDER BY hostname").bind(id),
    c.env.DB.prepare(
      `SELECT s.id, s.host_id, s.pack_code, s.pack_name, s.doc_version, s.agent_version, s.scanned_at, s.total, s.pass, s.fail, s.error, s.manual, s.na
       FROM scans s WHERE s.unit_id = ? AND s.scanned_at = (SELECT MAX(x.scanned_at) FROM scans x WHERE x.host_id = s.host_id AND x.pack_code = s.pack_code)`,
    ).bind(id),
    c.env.DB.prepare("SELECT email, role FROM unit_members WHERE unit_id = ? ORDER BY role, email").bind(id),
  ]);
  return page(c, unit.name, unitPage({
    unit, role,
    hosts: hosts.results as unknown as HostRow[],
    latest: latest.results as unknown as ScanRow[],
    members: members.results as unknown as MemberRow[],
  }));
});

manage.post("/units/:id/members", async (c) => {
  const id = c.req.param("id");
  const role = await roleIn(c, id);
  if (role !== "admin" && role !== "super") return denied(c);
  const form = await c.req.formData();
  const email = String(form.get("email") ?? "").trim().toLowerCase();
  const newRole = form.get("role") === "admin" ? "admin" : "viewer";
  if (!/^[^@\s]+@[^@\s]+$/.test(email)) return page(c, "成員", messagePage("加入失敗", "信箱格式錯誤。"), 400);
  await c.env.DB.prepare("INSERT INTO unit_members (unit_id, email, role) VALUES (?, ?, ?) ON CONFLICT (unit_id, email) DO UPDATE SET role = excluded.role")
    .bind(id, email, newRole).run();
  return c.redirect(`/manage/units/${id}`, 303);
});

manage.post("/units/:id/members/remove", async (c) => {
  const id = c.req.param("id");
  const role = await roleIn(c, id);
  if (role !== "admin" && role !== "super") return denied(c);
  const email = String((await c.req.formData()).get("email") ?? "").toLowerCase();
  if (email === c.get("user").email && role === "admin") return page(c, "成員", messagePage("無法移除", "不能移除自己。"), 400);
  await c.env.DB.prepare("DELETE FROM unit_members WHERE unit_id = ? AND email = ?").bind(id, email).run();
  return c.redirect(`/manage/units/${id}`, 303);
});

manage.post("/units/:id/reports", async (c) => {
  const id = c.req.param("id");
  const role = await roleIn(c, id);
  if (role !== "admin" && role !== "super") return denied(c);
  const unit = await c.env.DB.prepare("SELECT id, name FROM units WHERE id = ?").bind(id).first<{ id: string; name: string }>();
  if (!unit) return c.notFound();
  const files = (await c.req.formData()).getAll("files").filter((f): f is File => f instanceof File && f.size > 0);
  const rows: UploadRow[] = [];
  for (const f of files.slice(0, 50)) {
    if (f.size > MAX_BODY) { rows.push({ name: f.name, ok: false, message: "檔案過大" }); continue; }
    try {
      const rep = parseReport(JSON.parse(await f.text()));
      const saved = await storeReport(c.env, unit.id, rep);
      rows.push({ name: f.name, ok: true, message: saved.duplicate ? "已存在，略過" : "已匯入", host: rep.host.hostname, pack: `${rep.pack.code} ${rep.pack.name}`, scanId: saved.id });
    } catch (e) {
      rows.push({ name: f.name, ok: false, message: e instanceof ReportError ? e.message : e instanceof SyntaxError ? "不是檢測報告 JSON" : "匯入失敗" });
    }
  }
  return page(c, "上傳檢測報告", uploadResultPage(unit, rows), rows.length && rows.every((r) => !r.ok) ? 400 : 200);
});

function csvCell(v: unknown): string {
  let s = String(v ?? "");
  if (/^[=+\-@\t\r]/.test(s)) s = "'" + s;
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}
function csv(rows: unknown[][], filename: string): Response {
  const body = "﻿" + rows.map((r) => r.map(csvCell).join(",")).join("\r\n") + "\r\n";
  return new Response(body, {
    headers: {
      "content-type": "text/csv; charset=utf-8",
      "content-disposition": `attachment; filename*=UTF-8''${encodeURIComponent(filename)}`,
    },
  });
}

manage.get("/units/:id/latest.csv", async (c) => {
  const id = c.req.param("id");
  if (!(await roleIn(c, id))) return denied(c);
  const rows = await c.env.DB.prepare(
    `SELECT h.hostname, h.os_name, h.os_build, s.pack_code, s.pack_name, s.doc_version, s.scanned_at, s.total, s.pass, s.fail, s.error, s.manual, s.na
     FROM scans s JOIN hosts h ON h.id = s.host_id
     WHERE s.unit_id = ? AND s.scanned_at = (SELECT MAX(x.scanned_at) FROM scans x WHERE x.host_id = s.host_id AND x.pack_code = s.pack_code)
     ORDER BY h.hostname, s.pack_code`,
  ).bind(id).all<Record<string, string | number>>();
  return csv(
    [["電腦名稱", "作業系統", "版本", "TWGCB-ID", "名稱", "文件版本", "檢測時間", "全部", "符合", "不符合", "異常", "人工確認", "不適用"],
      ...rows.results.map((r) => [r.hostname, r.os_name, r.os_build, r.pack_code, r.pack_name, r.doc_version, fmtTime(String(r.scanned_at)), r.total, r.pass, r.fail, r.error, r.manual, r.na])],
    `TWGCB_${id}_最新結果.csv`,
  );
});

manage.get("/hosts/:id", async (c) => {
  const host = await c.env.DB.prepare(
    "SELECT h.*, u.name AS unit_name FROM hosts h JOIN units u ON u.id = h.unit_id WHERE h.id = ?",
  ).bind(c.req.param("id")).first<HostRow & { unit_id: string; unit_name: string }>();
  if (!host) return c.notFound();
  if (!(await roleIn(c, host.unit_id))) return denied(c);
  const scans = await c.env.DB.prepare(
    "SELECT * FROM scans WHERE host_id = ? ORDER BY pack_code, scanned_at DESC",
  ).bind(host.id).all<ScanRow>();
  return page(c, host.hostname, hostPage(host, scans.results));
});

async function loadScan(c: MC, id: string) {
  const scan = await c.env.DB.prepare(
    `SELECT s.*, h.hostname, u.name AS unit_name FROM scans s JOIN hosts h ON h.id = s.host_id JOIN units u ON u.id = s.unit_id WHERE s.id = ?`,
  ).bind(id).first<ScanRow & { unit_id: string; unit_name: string; hostname: string }>();
  if (!scan) return null;
  if (!(await roleIn(c, scan.unit_id))) return "denied" as const;
  return scan;
}

manage.get("/scans/:id{[a-f0-9]+\\.csv}", async (c) => {
  const scan = await loadScan(c, c.req.param("id").replace(/\.csv$/, ""));
  if (!scan) return c.notFound();
  if (scan === "denied") return denied(c);
  const rules = PACKS[scan.pack_code]?.rules ?? {};
  const rows = (await loadResults(c.env, scan.id))
    .map(([id, status, actual, detail]) => {
      const r = rules[id] ?? [0, "", "", ""];
      return [r[0] || "", id, r[1], r[2], r[3], actual, STATUS_LABEL[status], detail];
    })
    .sort((a, b) => Number(a[0]) - Number(b[0]));
  return csv([["項次", "TWGCB-ID", "類別", "原則設定名稱", "GCB設定值", "目前設定值", "檢測結果", "備註"], ...rows],
    `Report_${scan.pack_code} ${scan.pack_name}_${scan.hostname}.csv`);
});

manage.get("/scans/:id", async (c) => {
  const scan = await loadScan(c, c.req.param("id"));
  if (!scan) return c.notFound();
  if (scan === "denied") return denied(c);
  return page(c, `${scan.hostname} ${scan.pack_code}`, scanPage(scan, await loadResults(c.env, scan.id)));
});

manage.get("/compare", async (c) => {
  const a = await loadScan(c, c.req.query("a") ?? "");
  const b = await loadScan(c, c.req.query("b") ?? "");
  if (!a || !b) return c.notFound();
  if (a === "denied" || b === "denied") return denied(c);
  if (a.unit_id !== b.unit_id || a.pack_code !== b.pack_code) {
    return page(c, "比較", messagePage("無法比較", "只能比較同一單位、同一基準的檢測結果。"), 400);
  }
  const [older, newer] = a.scanned_at <= b.scanned_at ? [a, b] : [b, a];
  const [ra, rb] = await Promise.all([loadResults(c.env, older.id), loadResults(c.env, newer.id)]);
  return page(c, "比較", comparePage(older, newer, ra, rb));
});

manage.get("/agent", async (c) => {
  if (!c.get("user").superAdmin) return denied(c);
  return page(c, "上架檢測程式", agentPage(await agentInfo(c.env), c.req.query("sync") ?? null));
});

manage.post("/agent/sync", async (c) => {
  if (!c.get("user").superAdmin) return denied(c);
  const r: SyncResult = await syncAgentFromGitHub(c.env, true).catch((e) => ({ status: "error", message: String(e) }));
  const msg = "message" in r ? r.message : r.status === "updated" ? "已從 GitHub 更新" : "已是最新版";
  return c.redirect(`/manage/agent?sync=${encodeURIComponent(msg)}`, 303);
});

app.route("/manage", manage);

app.notFound((c) => c.html(layout("找不到頁面", "", c.get("viewer"), messagePage("找不到頁面", "網址可能已失效或紀錄已超過保存期限。", ["/", "回首頁"])), 404));

export default {
  fetch: app.fetch,
  async scheduled(event: ScheduledController, env: Env, ctx: ExecutionContext) {
    if (event.cron === PURGE_CRON) {
      ctx.waitUntil(purgeExpired(env).then((n) => console.log(`purged ${n} scans`)));
    } else {
      ctx.waitUntil(syncAgentFromGitHub(env).then((r) => console.log("agent sync", JSON.stringify(r))));
    }
  },
} satisfies ExportedHandler<Env>;

export { app };
