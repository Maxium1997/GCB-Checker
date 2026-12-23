import { html, raw } from "hono/html";
import type { HtmlEscapedString } from "hono/utils/html";
import type { User } from "../env";

type Content = HtmlEscapedString | Promise<HtmlEscapedString>;

const CSS = `
:root{--bg:#f7f9fa;--panel:#fff;--ink:#1f3038;--mute:#5d6f77;--line:#dde4e7;--accent:#0d7480;--accent-soft:#e3f0f1;
--pass:#2f7d4f;--fail:#b4402f;--error:#a8730f;--manual:#53607a;--na:#8a969b}
*{box-sizing:border-box}
html{scrollbar-gutter:stable;overflow-y:scroll}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 "Host Grotesk","Noto Sans TC",system-ui,sans-serif}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
header{border-bottom:1px solid var(--line);background:var(--panel)}
.bar{max-width:1180px;margin:0 auto;padding:14px 24px;display:flex;align-items:center;gap:28px}
.brand{font-weight:700;font-size:18px;color:var(--ink);letter-spacing:.02em}
.menu{display:none;width:40px;height:40px;border:1px solid var(--line);border-radius:8px;background:#fff;color:var(--ink);font-size:20px;line-height:1;cursor:pointer}
nav{display:flex;gap:20px;flex:1}nav a{color:var(--mute)}nav a.on{color:var(--ink);font-weight:600}
.who{color:var(--mute);font-size:13px;display:flex;gap:12px;white-space:nowrap}
main{max-width:1180px;margin:0 auto;padding:32px 24px 64px}
footer{max-width:1180px;margin:0 auto;padding:0 24px 32px;color:var(--mute);font-size:12px}
h1{font-size:26px;margin:0 0 20px;font-weight:650}h2{font-size:18px;margin:32px 0 12px;font-weight:650}
.grid{display:grid;gap:16px;grid-template-columns:repeat(auto-fill,minmax(240px,1fr))}
.card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:18px 20px}
.card h3{margin:0 0 6px;font-size:16px}.card p{margin:0;color:var(--mute)}
a.card{display:block;color:var(--ink)}a.card:hover{border-color:var(--accent);text-decoration:none}
.stats{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));margin-bottom:24px}
.stat{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px 16px}
.stat b{display:block;font-size:26px;font-weight:650}.stat span{color:var(--mute);font-size:13px}
.stat.pass b{color:var(--pass)}.stat.fail b{color:var(--fail)}.stat.error b{color:var(--error)}.stat.manual b{color:var(--manual)}
table{width:100%;border-collapse:collapse;background:var(--panel);border:1px solid var(--line);border-radius:10px;overflow:hidden}
th,td{overflow-wrap:anywhere;padding:9px 12px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{background:#eef3f5;font-weight:600;font-size:13px;color:var(--mute);white-space:nowrap}
tr:last-child td{border-bottom:0}td.num{text-align:right;font-variant-numeric:tabular-nums}
td.pre{white-space:pre-line}td.mono,.mono{overflow-wrap:normal;font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px;word-break:break-all}
.tag{display:inline-block;padding:1px 8px;border-radius:99px;font-size:12px;font-weight:600;white-space:nowrap}
.tag.pass{background:#e2f1e8;color:var(--pass)}.tag.fail{background:#f8e5e1;color:var(--fail)}
.tag.error{background:#f7eedb;color:var(--error)}.tag.manual{background:#e6e9f0;color:var(--manual)}.tag.na{background:#eef0f1;color:var(--na)}
.btn{display:inline-block;background:var(--accent);color:#fff;border:0;border-radius:8px;padding:9px 16px;font:inherit;font-weight:600;cursor:pointer}
.btn:hover{text-decoration:none;filter:brightness(1.08)}.btn.ghost{background:var(--accent-soft);color:var(--accent)}
.btn.small{padding:4px 10px;font-size:13px}
form.inline{display:inline}
input[type=text],input[type=email],input[type=search],select{font:inherit;padding:8px 10px;border:1px solid var(--line);border-radius:8px;background:#fff;color:var(--ink)}
.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:12px 0}
.tabs{display:flex;gap:6px;margin:12px 0}.tabs button{font:inherit;border:1px solid var(--line);background:#fff;border-radius:99px;padding:4px 14px;cursor:pointer;color:var(--mute)}
.tabs button.on{background:var(--ink);color:#fff;border-color:var(--ink)}
.nw{white-space:nowrap}td.pre.nw{white-space:pre}
.mute{color:var(--mute)}.small{font-size:13px}
ol.steps{padding-left:20px}ol.steps li{margin:6px 0}
.notice{background:var(--accent-soft);border-radius:10px;padding:12px 16px;margin:12px 0}
.delta-up{color:var(--pass)}.delta-down{color:var(--fail)}
details.grp{margin:0 0 10px}details.grp>summary{cursor:pointer;padding:6px 2px;color:var(--mute);font-size:14px;list-style-position:inside}
details.grp>summary b{color:var(--ink);font-weight:600;margin-right:6px}
.search{min-width:280px}
.dlcard{display:flex;flex-direction:column}.dlcard .row{margin:auto 0 0;padding-top:12px}
.steps3{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(220px,1fr))}
.step{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:18px 20px}
.step b{display:inline-grid;place-items:center;width:28px;height:28px;border-radius:99px;background:var(--accent-soft);color:var(--accent);font-size:14px}
.step h3{margin:10px 0 4px;font-size:16px}.step p{margin:0;color:var(--mute)}
ul.plain{padding-left:20px}ul.plain li{margin:6px 0}
.cmdrow{display:flex;gap:10px;align-items:center;margin:8px 0}.cmdrow code{flex:1;min-width:0}
details.grp>p,details.grp>ol{margin-left:4px}
code.cmd{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:8px 12px;font-size:13px;user-select:all;overflow-wrap:anywhere}
@media (pointer:coarse){input[type=text],input[type=email],input[type=search],select{font-size:16px}}
@media (max-width:720px){
.bar{flex-wrap:wrap;gap:0;padding:12px 16px}
.menu{display:inline-grid;place-items:center;margin-left:auto}
nav,.who{display:none}
header.open nav{display:flex;flex-direction:column;flex-basis:100%;gap:0;margin-top:10px;border-top:1px solid var(--line)}
header.open nav a{padding:12px 4px;border-bottom:1px solid var(--line)}
header.open .who{display:flex;flex-basis:100%;justify-content:space-between;padding:12px 4px 4px}
main{padding:20px 16px 48px}
h1{font-size:22px;margin-bottom:16px}h2{font-size:17px;margin-top:26px}
.row input,.row select,.search{flex:1 1 180px;min-width:0}
.row .btn{flex:none}
.tabs{flex-wrap:wrap}
table{display:block;overflow-x:auto;-webkit-overflow-scrolling:touch}
table.two,table.stack{overflow:visible}
.two tbody,.stack tbody{display:block}
.two tr.h,.stack tr.h{display:none}
.two tr,.stack tr{display:flex;flex-wrap:wrap;align-items:baseline;column-gap:10px;row-gap:2px;padding:10px 14px;border-bottom:1px solid var(--line)}
.two tr:last-child,.stack tr:last-child{border-bottom:0}
.two tr[hidden],.stack tr[hidden]{display:none}
.two tr::after,.stack tr::after{content:"";order:1;flex-basis:100%;height:0}
.two td,.stack td{border:0;padding:0;width:auto!important}
.two .grow{flex:1;min-width:0}
.two .l2{order:2;color:var(--mute);font-size:13px}
.two td.num{text-align:left}
.stack .end{margin-left:auto}
.stack .o2{order:2;flex-basis:100%}.stack .o3{order:3;flex-basis:100%}.stack .o4{order:4;flex-basis:100%}
.stack .o3.mute,.stack .o2.mute{font-size:13px}
.lab::before{content:attr(data-l);color:var(--mute);font-size:12px;margin-right:6px}
.stack .lab::before{display:block;margin:4px 0 0}
.stack .lab.inl::before{display:inline;margin:0 6px 0 0}
.stack .l2{order:2;color:var(--mute);font-size:13px}
.stack td.num{text-align:left}
}
`;

export const SITE = "https://twgcb.dotwebsite.cc";

/** 公開頁面給 path 與 desc 才會被搜尋引擎收錄；其餘（管理、錯誤頁）一律 noindex。 */
export type PageMeta = { path: string; desc: string };

export function layout(title: string, active: string, user: User | null, body: Content, meta?: PageMeta) {
  const link = (href: string, key: string, label: string) =>
    html`<a href="${href}"${active === key ? html` class="on" aria-current="page"` : ""}>${label}</a>`;
  return html`<!doctype html>
<html lang="zh-Hant-TW">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>${title} · TWGCB</title>
${meta
  ? html`<meta name="description" content="${meta.desc}">
<link rel="canonical" href="${SITE}${meta.path}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="TWGCB">
<meta property="og:locale" content="zh_TW">
<meta property="og:title" content="${title} · TWGCB">
<meta property="og:description" content="${meta.desc}">
<meta property="og:url" content="${SITE}${meta.path}">
<meta name="twitter:card" content="summary">`
  : html`<meta name="robots" content="noindex, nofollow">`}
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Host+Grotesk:wght@400;600;700&family=Noto+Sans+TC:wght@400;500;700&display=swap" rel="stylesheet">
<style>${raw(CSS)}</style>
<script src="/site.js" defer></script>
</head>
<body>
<header><div class="bar">
<a class="brand" href="/">TWGCB</a>
<button type="button" class="menu" aria-label="選單" aria-expanded="false" aria-controls="nav">☰</button>
<nav id="nav">${link("/", "home", "首頁")}${link("/download", "download", "檢測程式")}${link("/docs", "docs", "文件中心")}${link("/manage", "manage", "單位管理")}</nav>
<span class="who">${user ? html`${user.email}<a href="/cdn-cgi/access/logout">登出</a>` : html`<a href="/manage">登入</a>`}</span>
</div></header>
<main>${body}</main>
<footer>© 2026 DOT. All rights reserved.</footer>
</body>
</html>`;
}

export function statusTag(status: string) {
  const label: Record<string, string> = { pass: "符合", fail: "不符合", error: "異常", manual: "人工確認", na: "不適用" };
  return html`<span class="tag ${status}">${label[status] ?? status}</span>`;
}

export function summaryCards(s: { total: number; pass: number; fail: number; error: number; manual: number }) {
  return html`<div class="stats">
<div class="stat"><b>${s.total}</b><span>全部檢查規則</span></div>
<div class="stat pass"><b>${s.pass}</b><span>符合</span></div>
<div class="stat fail"><b>${s.fail}</b><span>不符合</span></div>
<div class="stat error"><b>${s.error}</b><span>異常</span></div>
${s.manual ? html`<div class="stat manual"><b>${s.manual}</b><span>人工確認</span></div>` : ""}
</div>`;
}

/** 台北時間顯示 */
export function fmtTime(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  const t = new Date(d.getTime() + 8 * 3600_000).toISOString();
  return `${t.slice(0, 10)} ${t.slice(11, 16)}`;
}
