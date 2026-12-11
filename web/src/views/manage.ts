import { html } from "hono/html";
import { PACKS, SCOPES, type Scope } from "../catalog";
import { GITHUB_REPO, RELEASE_TAG, type AgentInfo } from "../agent";
import type { StoredResult } from "../reports";
import { fmtTime, statusTag, summaryCards } from "./layout";

export interface UnitRow { id: string; name: string; hosts: number; scans: number; role: string }
export interface HostRow { id: string; hostname: string; os_name: string | null; os_build: string | null; chrome_version: string | null; edge_version: string | null; last_seen: string }
export interface ScanRow { id: string; host_id: string; hostname?: string; pack_code: string; pack_name: string; doc_version: string | null; agent_version: string | null; scanned_at: string; total: number; pass: number; fail: number; error: number; manual: number; na: number }
export interface MemberRow { email: string; role: string }

const ROLE: Record<string, string> = { admin: "管理者", viewer: "檢視者", super: "系統管理者" };

export function unitsPage(units: UnitRow[], superAdmin: boolean) {
  return html`<h1>單位管理</h1>
${superAdmin ? html`<div class="row"><a class="btn ghost" href="/manage/agent">上架檢測程式</a></div>` : ""}
${units.length
  ? html`<table class="stack"><tr class="h"><th>單位</th><th>代號</th><th class="num">電腦</th><th class="num">檢測紀錄</th><th>身分</th></tr>
${units.map((u) => html`<tr><td><a href="/manage/units/${u.id}">${u.name}</a></td><td class="mono l2">${u.id}</td><td class="num l2 lab inl" data-l="電腦">${u.hosts}</td><td class="num l2 lab inl" data-l="檢測紀錄">${u.scans}</td><td class="end">${ROLE[u.role] ?? u.role}</td></tr>`)}
</table>`
  : html`<p class="mute">${superAdmin ? "尚無單位，請在下方新增。" : "尚未加入任何單位，請洽系統管理者。"}</p>`}
${superAdmin
  ? html`<h2>新增單位</h2>
<form method="post" action="/manage/units" class="row">
<input type="text" name="name" placeholder="單位名稱" required maxlength="60">
<input type="text" name="id" placeholder="代號（英數小寫）" required pattern="[a-z0-9-]{2,40}" maxlength="40">
<input type="email" name="admin" placeholder="單位管理者信箱">
<button class="btn">新增</button></form>`
  : ""}`;
}

function packCell(scan: ScanRow | undefined, label: string) {
  if (!scan) return html`<td class="mute o4 lab inl" data-l="${label}">—</td>`;
  const pct = scan.total ? Math.round((scan.pass / scan.total) * 100) : 0;
  return html`<td class="o4 lab inl" data-l="${label}"><a href="/manage/scans/${scan.id}">${pct}%</a> <span class="mute small">${scan.fail} 不符合${scan.error ? html`・${scan.error} 異常` : ""}</span></td>`;
}

export function unitPage(opts: {
  unit: { id: string; name: string; key_version: number };
  role: string;
  hosts: HostRow[];
  latest: ScanRow[];
  members: MemberRow[];
  agentReady: boolean;
}) {
  const { unit, role, hosts, latest, members, agentReady } = opts;
  const codes = [...new Set([...Object.keys(PACKS), ...latest.map((s) => s.pack_code)])].filter((c) => latest.some((s) => s.pack_code === c));
  const byHost = new Map<string, Map<string, ScanRow>>();
  for (const s of latest) {
    if (!byHost.has(s.host_id)) byHost.set(s.host_id, new Map());
    byHost.get(s.host_id)!.set(s.pack_code, s);
  }
  const canAdmin = role === "admin" || role === "super";
  const totals = { total: 0, pass: 0, fail: 0, error: 0, manual: 0 };
  for (const s of latest) { totals.total += s.total; totals.pass += s.pass; totals.fail += s.fail; totals.error += s.error; totals.manual += s.manual; }
  return html`<h1>${unit.name}</h1>
<div class="row">
${agentReady
  ? html`<form method="get" action="/manage/units/${unit.id}/agent.zip" class="inline row" style="margin:0">
<select name="scope">${(Object.keys(SCOPES) as Scope[]).map((k) => html`<option value="${k}">${k === "all" ? "全部項目" : SCOPES[k].label}</option>`)}</select>
<button class="btn">下載單位版檢測程式</button></form>`
  : role === "super" ? html`<a class="btn ghost" href="/manage/agent">檢測程式尚未上架，前往上架</a>` : html`<span class="mute">檢測程式尚未上架</span>`}
<a class="btn ghost" href="/manage/units/${unit.id}/latest.csv">匯出最新結果 CSV</a>
</div>
<h2>電腦（${hosts.length}）</h2>
${canAdmin ? html`<form method="post" action="/manage/units/${unit.id}/reports" enctype="multipart/form-data" class="row">
<span class="mute small">離線檢測報告</span>
<input type="file" name="files" accept=".json,application/json" multiple required>
<button class="btn small">上傳</button></form>` : ""}
${summaryCards(totals)}
${hosts.length
  ? html`<table class="stack"><tr class="h"><th>電腦名稱</th><th>作業系統</th>${codes.map((c) => html`<th>${PACKS[c]?.name ?? c}</th>`)}<th>最後回報</th></tr>
${hosts.map((h) => html`<tr><td><a href="/manage/hosts/${h.id}">${h.hostname}</a></td><td class="small l2">${h.os_name ?? ""} ${h.os_build ?? ""}</td>${codes.map((c) => packCell(byHost.get(h.id)?.get(c), PACKS[c]?.name ?? c))}<td class="small end mute">${fmtTime(h.last_seen)}</td></tr>`)}
</table>`
  : html`<p class="mute">尚無回報。</p>`}
<h2>成員</h2>
<table class="stack"><tr class="h"><th>信箱</th><th>身分</th>${canAdmin ? html`<th></th>` : ""}</tr>
${members.length ? "" : html`<tr><td class="mute" colspan="3">尚無成員</td></tr>`}
${members.map((m) => html`<tr><td>${m.email}</td><td class="l2">${ROLE[m.role]}</td>${canAdmin
  ? html`<td class="end"><form class="inline" method="post" action="/manage/units/${unit.id}/members/remove"><input type="hidden" name="email" value="${m.email}"><button class="btn small ghost">移除</button></form></td>`
  : ""}</tr>`)}
</table>
${canAdmin
  ? html`<form method="post" action="/manage/units/${unit.id}/members" class="row">
<input type="email" name="email" placeholder="信箱" required>
<select name="role"><option value="viewer">檢視者</option><option value="admin">管理者</option></select>
<button class="btn">加入</button></form>
<h2>回報金鑰</h2>
<div class="row"><span class="mute">目前第 ${unit.key_version} 版。換發後，舊版單位檢測程式將無法回報。</span>
<form class="inline" method="post" action="/manage/units/${unit.id}/rotate-key"><button class="btn small ghost">換發金鑰</button></form></div>`
  : ""}`;
}

export function hostPage(host: HostRow & { unit_id: string; unit_name: string }, scans: ScanRow[]) {
  const codes = [...new Set(scans.map((s) => s.pack_code))];
  return html`<p class="small"><a href="/manage/units/${host.unit_id}">${host.unit_name}</a></p>
<h1>${host.hostname}</h1>
<p class="mute small">${host.os_name ?? ""} ${host.os_build ?? ""}${host.chrome_version ? html`・Chrome ${host.chrome_version}` : ""}${host.edge_version ? html`・Edge ${host.edge_version}` : ""}</p>
${codes.map((code) => {
  const list = scans.filter((s) => s.pack_code === code);
  return html`<h2>${PACKS[code]?.name ?? list[0].pack_name} <span class="mute small mono">${code}</span></h2>
<form method="get" action="/manage/compare">
<table class="stack"><tr class="h"><th>比較</th><th>檢測時間</th><th class="num">全部</th><th class="num">符合</th><th class="num">不符合</th><th class="num">異常</th><th>文件版本</th><th></th></tr>
${list.map((s, i) => html`<tr>
<td><input type="radio" name="a" value="${s.id}" ${i === 1 ? "checked" : ""}> <input type="radio" name="b" value="${s.id}" ${i === 0 ? "checked" : ""}></td>
<td>${fmtTime(s.scanned_at)}</td><td class="num l2 lab inl" data-l="全部">${s.total}</td><td class="num l2 lab inl" data-l="符合">${s.pass}</td><td class="num l2 lab inl" data-l="不符合">${s.fail}</td><td class="num l2 lab inl" data-l="異常">${s.error}</td>
<td class="l2">v${s.doc_version ?? ""}</td><td class="end"><a href="/manage/scans/${s.id}">檢視</a></td></tr>`)}
</table>
${list.length > 1 ? html`<div class="row"><span class="mute small">左欄選較早、右欄選較新</span><button class="btn small">比較</button></div>` : ""}
</form>`;
})}
${scans.length ? "" : html`<p class="mute">保存期限內沒有檢測紀錄。</p>`}`;
}

function ruleInfo(code: string, id: string) {
  const r = PACKS[code]?.rules[id];
  return r ? { seq: r[0], category: r[1], title: r[2], expected: r[3] } : { seq: 0, category: "", title: id, expected: "" };
}

export function scanPage(scan: ScanRow & { unit_id: string; unit_name: string }, results: StoredResult[]) {
  const rows = results
    .map(([id, status, actual, detail]) => ({ id, status, actual, detail, ...ruleInfo(scan.pack_code, id) }))
    .sort((a, b) => a.seq - b.seq || a.id.localeCompare(b.id));
  return html`<p class="small"><a href="/manage/units/${scan.unit_id}">${scan.unit_name}</a> ／ <a href="/manage/hosts/${scan.host_id}">${scan.hostname}</a></p>
<h1>${scan.pack_code} ${scan.pack_name}</h1>
<p class="mute small">檢測時間 ${fmtTime(scan.scanned_at)}・文件 v${scan.doc_version ?? ""}・檢測程式 ${scan.agent_version ?? ""}</p>
${summaryCards(scan)}
<div class="row">
<div class="tabs" id="tabs"><button class="on" data-f="">全部</button><button data-f="fail">不符合</button><button data-f="error">異常</button><button data-f="pass">符合</button>${scan.manual ? html`<button data-f="manual">人工確認</button>` : ""}${scan.na ? html`<button data-f="na">不適用</button>` : ""}</div>
<a class="btn small ghost" href="/manage/scans/${scan.id}.csv">下載 CSV</a>
</div>
<table id="results" class="stack" style="table-layout:fixed"><tr class="h"><th style="width:56px">項次</th><th style="width:150px">TWGCB-ID</th><th style="width:130px">類別</th><th>原則設定名稱</th><th style="width:22%">GCB設定值</th><th style="width:22%">目前設定值</th><th style="width:96px">檢測結果</th></tr>
${rows.map((r) => html`<tr data-s="${r.status}"><td class="num mute">${r.seq || ""}</td><td class="mono nw">${r.id}</td><td class="small o3 mute">${r.category}</td><td class="o2">${r.title}</td><td class="pre small o4 lab" data-l="GCB設定值">${r.expected}</td><td class="pre small o4 lab" data-l="目前設定值">${r.actual}${r.detail ? html`<div class="mute">${r.detail}</div>` : ""}</td><td class="end">${statusTag(r.status)}</td></tr>`)}
</table>
<script>
document.getElementById('tabs').addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;
document.querySelectorAll('#tabs button').forEach(x=>x.classList.toggle('on',x===b));const f=b.dataset.f;
document.querySelectorAll('#results tr[data-s]').forEach(r=>{r.hidden=f&&r.dataset.s!==f});});
</script>`;
}

export function comparePage(a: ScanRow & { unit_id: string; unit_name: string }, b: ScanRow, ra: StoredResult[], rb: StoredResult[]) {
  const ma = new Map(ra.map((r) => [r[0], r]));
  const mb = new Map(rb.map((r) => [r[0], r]));
  const ids = [...new Set([...ma.keys(), ...mb.keys()])];
  const changed = ids
    .filter((id) => ma.get(id)?.[1] !== mb.get(id)?.[1] || ma.get(id)?.[2] !== mb.get(id)?.[2])
    .map((id) => ({ id, a: ma.get(id), b: mb.get(id), ...ruleInfo(b.pack_code, id) }))
    .sort((x, y) => x.seq - y.seq || x.id.localeCompare(y.id));
  const fixed = changed.filter((c) => c.a?.[1] !== "pass" && c.b?.[1] === "pass").length;
  const broke = changed.filter((c) => c.a?.[1] === "pass" && c.b && c.b[1] !== "pass").length;
  const delta = (x: number, y: number) => {
    const d = y - x;
    return d === 0 ? "" : html` <span class="small">(${d > 0 ? "+" : ""}${d})</span>`;
  };
  return html`<p class="small"><a href="/manage/units/${a.unit_id}">${a.unit_name}</a> ／ <a href="/manage/hosts/${b.host_id}">${b.hostname}</a></p>
<h1>比較：${b.pack_code} ${b.pack_name}</h1>
<table class="stack">
<tr class="h"><th></th><th>檢測時間</th><th class="num">全部</th><th class="num">符合</th><th class="num">不符合</th><th class="num">異常</th></tr>
<tr><td class="mute">較早</td><td><a href="/manage/scans/${a.id}">${a.hostname}・${fmtTime(a.scanned_at)}</a></td><td class="num l2 lab inl" data-l="全部">${a.total}</td><td class="num l2 lab inl" data-l="符合">${a.pass}</td><td class="num l2 lab inl" data-l="不符合">${a.fail}</td><td class="num l2 lab inl" data-l="異常">${a.error}</td></tr>
<tr><td class="mute">較新</td><td><a href="/manage/scans/${b.id}">${b.hostname}・${fmtTime(b.scanned_at)}</a></td><td class="num l2 lab inl" data-l="全部">${b.total}${delta(a.total, b.total)}</td><td class="num l2 lab inl" data-l="符合">${b.pass}${delta(a.pass, b.pass)}</td><td class="num l2 lab inl" data-l="不符合">${b.fail}${delta(a.fail, b.fail)}</td><td class="num l2 lab inl" data-l="異常">${b.error}${delta(a.error, b.error)}</td></tr>
</table>
<div class="stats" style="margin-top:16px">
<div class="stat"><b>${changed.length}</b><span>有變動</span></div>
<div class="stat pass"><b>${fixed}</b><span>改為符合</span></div>
<div class="stat fail"><b>${broke}</b><span>改為不符合</span></div>
</div>
${changed.length
  ? html`<table class="stack" style="table-layout:fixed"><tr class="h"><th style="width:56px">項次</th><th style="width:150px">TWGCB-ID</th><th>原則設定名稱</th><th style="width:22%">GCB設定值</th><th style="width:20%">較早</th><th style="width:20%">較新</th></tr>
${changed.map((c) => html`<tr><td class="num mute">${c.seq || ""}</td><td class="mono nw">${c.id}</td><td class="o2">${c.title}</td><td class="pre small o4 lab" data-l="GCB設定值">${c.expected}</td>
<td class="small o4 lab" data-l="較早">${c.a ? html`${statusTag(c.a[1])}<div class="pre">${c.a[2]}</div>` : html`<span class="mute">無</span>`}</td>
<td class="small o4 lab" data-l="較新">${c.b ? html`${statusTag(c.b[1])}<div class="pre">${c.b[2]}</div>` : html`<span class="mute">無</span>`}</td></tr>`)}
</table>`
  : html`<p class="mute">兩次檢測結果相同。</p>`}`;
}

export function agentPage(info: AgentInfo | null, notice: string | null) {
  return html`<p class="small"><a href="/manage">單位管理</a></p>
<h1>上架檢測程式</h1>
${notice ? html`<div class="notice">${notice}</div>` : ""}
${info
  ? html`<table><tr><th>來源</th><th>大小</th><th>更新時間</th><th>SHA256</th></tr>
<tr><td>${info.source === "github" ? "GitHub" : html`網頁上傳${info.by ? html` <span class="mute small">${info.by}</span>` : ""}`}</td><td>${(info.size / 1048576).toFixed(1)} MB</td><td>${fmtTime(info.uploaded)}</td><td class="mono">${info.sha256 || "—"}</td></tr></table>`
  : html`<p class="mute">尚未上架。</p>`}
<h2>從 GitHub 更新</h2>
<div class="row">
<span class="mute small"><a href="https://github.com/${GITHUB_REPO}/releases/tag/${RELEASE_TAG}" rel="noopener" target="_blank">${GITHUB_REPO} · ${RELEASE_TAG}</a>，每小時自動同步</span>
<form class="inline" method="post" action="/manage/agent/sync"><button class="btn small">立即同步</button></form>
</div>
<h2>網頁上傳</h2>
<form method="post" action="/manage/agent" enctype="multipart/form-data" class="row">
<input type="file" name="file" accept=".zip" required>
<button class="btn small">上傳 GCBChecker.zip</button></form>`;
}

export interface UploadRow { name: string; ok: boolean; message: string; host?: string; pack?: string; scanId?: string }

export function uploadResultPage(unit: { id: string; name: string }, rows: UploadRow[]) {
  return html`<p class="small"><a href="/manage/units/${unit.id}">${unit.name}</a></p>
<h1>上傳檢測報告</h1>
${rows.length
  ? html`<table><tr><th>檔案</th><th>電腦名稱</th><th>基準</th><th>結果</th></tr>
${rows.map((r) => html`<tr><td class="small">${r.name}</td><td>${r.host ?? ""}</td><td>${r.pack ?? ""}</td><td>${r.ok
    ? html`<span class="tag pass">${r.message}</span>${r.scanId ? html` <a class="small" href="/manage/scans/${r.scanId}">檢視</a>` : ""}`
    : html`<span class="tag fail">${r.message}</span>`}</td></tr>`)}
</table>`
  : html`<p class="mute">沒有選擇檔案。</p>`}
<p><a href="/manage/units/${unit.id}">回單位頁</a></p>`;
}

export function messagePage(title: string, message: string, back: [string, string] = ["/manage", "回單位管理"]) {
  return html`<h1>${title}</h1><p>${message}</p><p><a href="${back[0]}">${back[1]}</a></p>`;
}
